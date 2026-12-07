# Arabic ClaimGraph

Arabic ClaimGraph is a research project on knowledge extraction from Arabic
social discussions. The long-term goal is to identify claim/insight units in
discussion threads, detect relations and stance between them, group
semantically similar claims, build a claim graph, and produce grounded
summaries with source citations.

This repository currently contains the **data collection audit, cleaning, and
readiness pipeline**. The supervised models have not been trained and their
training code is not part of this repository yet.

## Project status

| Area | Status |
|---|---|
| Data collection | Completed |
| Initial data audit and cleaning | Completed |
| V2 as primary dataset | Yes |
| V1 kept separate from V2 | Yes |
| Annotation templates and guidelines | Prepared |
| Annotation progress | **0 / 400 threads annotated** |
| Arabic preprocessing | Started; final validation still required |
| Model 1 (insight extraction) | **Not trained** |
| Model 2 (relation and stance detection) | **Not trained** |
| Model 3 (semantic claim matching) | **Not trained** |

The corpus is usable for annotation sampling and exploratory/unsupervised
work, but it is **not ready for supervised model training** because there are
no labels yet.

## Objectives

The planned end-to-end workflow (from the project design documents) is:

1. Collect Arabic discussion threads and comments.
2. Annotate insight units, relations between claims, and groups of
   semantically similar claims.
3. Apply Arabic NLP preprocessing: normalisation, language/script detection,
   dialect detection, Arabizi detection, tokenisation, and sentence
   segmentation.
4. **Model 1 - Insight extraction:** classify meaningful insight units into
   `EXP` (explanation), `COR` (correction), `OPN` (opinion), `EXM` (example),
   `XPR` (experience), and `ADV` (advice).
5. **Model 2 - Relation and stance detection:** pair classification into
   support, contradict, correct, extend, and unrelated, with stance labels.
6. **Model 3 - Semantic claim matching:** sentence embeddings plus clustering,
   followed by validation that unrelated or contradictory claims are not
   merged.
7. Build the claim graph and assign discussion-level claim statuses.
8. Generate grounded briefs with citations and evaluate the system.

Only step 1 and the data-audit portion of steps 2-3 exist in code so far.

## Dataset summary

The audit was computed from the files on disk (filenames were not trusted).
See `reports/final_report.md` and `reports/dataset_inventory.md` for the full
results.

| Version | Threads | Comments | Top-level | Replies | Distinct commenters | Max depth |
|---|---|---|---|---|---|---|
| V1 | 763 | 33,924 | 12,986 | 20,938 | 11,145 | 30 |
| V2 (primary) | 871 | 31,414 | 12,263 | 19,151 | 11,683 | 30 |

- V1 and V2 are **overlapping releases**, not disjoint: 401 shared thread IDs
  and 16,199 shared comment IDs. They are kept in separate split files and
  must not be merged without deduplication.
- The annotation sheet has 400 unique V2 threads and **0 labels**.
- Thread-level corpus splits are provided at 70/15/15 with seed `42`.
- Audit readiness: corpus integrity = `READY WITH WARNINGS`; supervised ML =
  `NOT READY`.

## Current pipeline (implemented)

The entry point is `scripts/run_data_audit.py`. It runs seven stages:

1. **Inventory** (`inventory.py`): file formats, row/column counts, schemas,
   hashes, V1/V2 relationships, documented-vs-computed count checks.
2. **Data quality** (`quality_audit.py`): required fields, duplicates,
   numeric ranges, cross-file consistency, cross-version conflicts, severity
   summary, quarantine candidates.
3. **Thread tree validation** (`tree_validation.py`): parent links, roots,
   cycles, depth consistency, missing parents, unreachable comments.
4. **Annotation validation** (`annotation_validation.py`): sheet structure,
   thread coverage, excerpt references, cross-field consistency, label
   validation, and inter-annotator agreement when labels exist.
5. **ML readiness and splits** (`ml_readiness.py`): thread-level stratified
   splits, leakage checks, duplicate detection, label distribution, readiness
   verdict.
6. **Processed and clean datasets** (`cleaning.py`): derived text fields,
   tree flags, normalised annotation copy, clean CSV/JSONL outputs, quarantine
   files.
7. **Statistics and reports** (`statistics_report.py`, `report_writer.py`):
   `reports/*.md`, `reports/audit_summary.json`, and `reports/figures/*.png`.

Supporting modules: `config.py` (paths, schemas, codebook constants),
`io_utils.py` (I/O, hashing, logging), and `text_analysis.py` (derived Arabic
normalisation, script/language classification, Arabizi heuristic, dialect cue
inputs). Original text is never modified.

## Repository structure

```text
Arabic-ClaimGraph/
├── README.md
├── .gitignore
├── requirements.txt
├── data/
│   ├── README.md              # required data layout + licensing (committed)
│   ├── V1/                    # original V1 sources (not committed)
│   ├── V2/                    # original V2 sources (not committed)
│   ├── raw/                   # verified copies (not committed)
│   ├── processed/             # generated (not committed)
│   ├── clean/                 # generated (not committed)
│   ├── annotations/           # generated normalised sheet (not committed)
│   ├── splits/                # generated splits (not committed)
│   └── quarantine/            # generated invalid-record lists (not committed)
├── scripts/
│   ├── __init__.py
│   ├── config.py
│   ├── io_utils.py
│   ├── text_analysis.py
│   ├── inventory.py
│   ├── quality_audit.py
│   ├── tree_validation.py
│   ├── annotation_validation.py
│   ├── ml_readiness.py
│   ├── cleaning.py
│   ├── statistics_report.py
│   ├── report_writer.py
│   └── run_data_audit.py
└── reports/
    ├── final_report.md
    ├── dataset_inventory.md
    ├── data_quality_report.md
    ├── thread_tree_report.md
    ├── annotation_validation_report.md
    ├── ml_readiness_report.md
    ├── audit_summary.json
    └── figures/
        ├── annotation_coverage.png
        ├── comments_per_thread.png
        ├── depth_distribution.png
        ├── issue_severity.png
        ├── language_distribution.png
        ├── missing_duplicates.png
        ├── split_distribution.png
        ├── threads_by_subreddit.png
        └── threads_comments_by_year.png
```

## Setup

Tested with Python 3.11.9 on Windows. The code depends on pandas, NumPy, and
Matplotlib.

```powershell
git clone https://github.com/NsElgezawy/Arabic-ClaimGraph.git
cd Arabic-ClaimGraph

python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Restore the data

Dataset files are **not** in the repository. Read `data/README.md` and place
the original files in `data/V1/` and `data/V2/` using the exact filenames and
SHA-256 checksums listed there. The verified copies currently available in
this handoff folder are under `data/raw/`; they can be used to restore the
original layout.

## Execution

Run the full audit from the repository root:

```powershell
python scripts/run_data_audit.py
```

Useful option:

```powershell
python scripts/run_data_audit.py --skip-raw-copy
```

`--skip-raw-copy` skips refreshing `data/raw/` from the originals. It does not
change the input location: the pipeline still reads `data/V1/` and `data/V2/`.
The audit overwrites the generated outputs under `data/` and `reports/`; it
never modifies the original source files.

The run uses seed `42`. Expected console result:

```text
Audit complete. Open reports/final_report.md for the summary.
```

## What has been completed

- V1 and V2 data collection and inventory.
- File-level validation: encoding, row/column counts, schemas, hashes.
- Data-quality audit: required fields, duplicates, numeric validity,
  cross-file and cross-version consistency.
- Thread-tree validation: parent links, roots, cycles, depth checks, orphan
  reporting.
- Annotation-sheet validation: 400 unique V2 threads, excerpt references,
  cross-field consistency. No labels exist yet, so no agreement was computed.
- Thread-level 70/15/15 splits with leakage checks for both versions.
- Processed, clean, quarantine, annotation-normalised, and split outputs.
- Markdown reports and figures under `reports/`.
- Arabic text analysis helpers: normalisation, script/language classification,
  Arabic ratio, Arabizi heuristic, URL/mention/emoji flags, dialect cue inputs.
- V1 and V2 kept separate; V2 treated as primary.

## Remaining work

1. **Annotate the 400 threads.** Two independent annotators must fill separate
   copies of the annotation sheet. Currently 0/400 threads are annotated.
2. **Validate inter-annotator agreement** after both copies are complete, then
   re-run the audit so label and agreement checks execute.
3. **Finish and validate Arabic preprocessing.** The derived fields exist, but
   tokenisation, sentence segmentation, dialect detection, and Arabizi handling
   still need final validation for model use.
4. **Train Model 1** for insight-unit extraction (six categories).
5. **Train Model 2** for relation and stance detection (pair classification).
6. **Build and validate Model 3** for semantic claim matching and clustering.
7. **Build the claim graph and status assignment** once labels and relations
   exist.
8. **Implement grounded generation and evaluation** (citation accuracy,
   factual consistency, corrected-claim leakage, baselines, ablations).
9. **Confirm data permissions/licensing** before publishing any dataset
   contents or annotation text.
10. **Resolve open audit questions:** V2 `year` semantics (thread year vs
    comment year), orphan policy, V1/V2 analysis policy, code-switching
    encoding, the 7 cross-version whitespace body differences, and the 2 empty
    V1 threads (`1xiiq7r`, `1wyx8bf`).

## Notes for the next developer

- Start with `data/README.md`. The pipeline expects original sources under
  `data/V1/` and `data/V2/`; those originals were not in the handoff folder.
  The verified copies under `data/raw/` match the expected checksums.
- Read `reports/final_report.md` first, then the inventory, quality, tree,
  annotation, and ML-readiness reports.
- Do not merge V1 and V2 without deduplication: they share 401 threads and
  16,199 comment IDs.
- Do not treat the existing splits as supervised training splits until the
  labels are filled and validated. They are thread-level and leak-free, but
  they currently have zero labels.
- Do not commit dataset files, annotation text, `.env` files, keys, tokens, or
  credentials. `.gitignore` excludes `data/` except `data/README.md`.
- The annotation guide referenced by the code (`annotation_guide.pdf`) is not
  present in this repository. The codebook categories are defined in
  `scripts/config.py`, but the full guideline document must be supplied before
  annotation.
- The reports are generated artifacts from the audit run dated 2026-12-07.
  Regenerate them after any data or pipeline change.

## License and data use

No license has been granted for the underlying Reddit data. Do not redistribute
dataset contents until permission and privacy review are complete. See
`data/README.md` for details.
