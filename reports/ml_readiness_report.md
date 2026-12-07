# ML Readiness Report

| Area | Verdict |
|---|---|
| Corpus integrity | READY WITH WARNINGS |
| Supervised ML | NOT READY |

## Reasons

- Annotation sheet has 0/400 labeled threads; all unit, stance, irony, dialect and key-point columns are empty.
- Only one empty annotation template exists; the guide requires two independent annotator copies before agreement can be computed.
- Splits provided are thread-level and usable for annotation sampling or self-supervised work, not for supervised claim/relation/stance training.
- V1 and V2 share 401 threads and 16199 comment IDs; versions must not be merged without deduplication.

## Split method
Splits are assigned at the **thread level** with a deterministic, stratified allocator (subreddit x year, seed `42`). Comments inherit their thread's split, so no comment can cross splits. Ratios are 70/15/15.

## V1 split distribution
| Split | Threads | Comments | Years | Thread script | Dialect proxy (cue argmax) |
|---|---|---|---|---|---|
| train | 523 | 23426 | 2018:8, 2019:5, 2020:6, 2021:5, 2022:6, 2023:32, 2024:64, 2025:91, 2026:306 | arabic:491, mixed:32 | n/a:523 |
| validation | 118 | 5593 | 2018:1, 2019:2, 2020:1, 2021:2, 2022:4, 2023:7, 2024:14, 2025:21, 2026:66 | arabic:110, mixed:8 | n/a:118 |
| test | 122 | 4905 | 2018:1, 2019:3, 2020:2, 2021:3, 2022:5, 2023:6, 2024:15, 2025:20, 2026:67 | arabic:113, mixed:9 | n/a:122 |
| total | 763 | 33924 |  |  |  |

## V2 split distribution
| Split | Threads | Comments | Years | Thread script | Dialect proxy (cue argmax) |
|---|---|---|---|---|---|
| train | 598 | 21377 | 2018:11, 2019:23, 2020:12, 2021:27, 2022:66, 2023:101, 2024:124, 2025:98, 2026:136 | arabic:516, mixed:82 | MSA:298, EGY:290, LEV:7, NONE:2, GLF:1 |
| validation | 139 | 5089 | 2018:1, 2019:3, 2020:4, 2021:6, 2022:14, 2023:25, 2024:29, 2025:24, 2026:33 | arabic:121, mixed:18 | MSA:72, EGY:67 |
| test | 134 | 4948 | 2018:3, 2019:5, 2020:5, 2021:4, 2022:14, 2023:24, 2024:27, 2025:21, 2026:31 | arabic:115, mixed:19 | MSA:79, EGY:47, LEV:6, GLF:1, NONE:1 |
| total | 871 | 31414 |  |  |  |

## Leakage checks
| Version | Each thread assigned once | Thread overlap | Comment overlap |
|---|---|---|---|
| V1 | True | {'train_validation': 0, 'train_test': 0, 'validation_test': 0} | {'train_validation': 0, 'train_test': 0, 'validation_test': 0} |
| V2 | True | {'train_validation': 0, 'train_test': 0, 'validation_test': 0} | {'train_validation': 0, 'train_test': 0, 'validation_test': 0} |

| Cross-version risk | Value |
|---|---|
| Shared threads | 401 |
| Shared comment IDs | 16199 |
| Shared-thread title conflicts | 0 |
| Shared-comment body conflicts | 7 |
| Versions merged | False |

V1 and V2 share thread and comment IDs. They are kept in separate split files; merging them without deduplication would leak identical threads/comments across splits.

## Duplicate threads
| Version | Exact title dups | Normalized title dups | Title+selftext hash dups |
|---|---|---|---|
| V1 | 0 | 0 | 0 |
| V2 | 0 | 0 | 0 |

## Label distribution across splits
Labels available: **False**. All unit/label columns are empty in annotation_sheet.csv, so no label distribution can be reported and no supervised split is valid.

| Split | Threads | Labeled threads | Units | Unit types |
|---|---|---|---|---|
| train | 264 | 0 | 0 | {} |
| validation | 66 | 0 | 0 | {} |
| test | 70 | 0 | 0 | {} |

## What is usable now
- Thread-level corpus splits for annotation sampling, self-supervised or retrieval experiments: `data/splits/V1_corpus_thread_splits.csv`, `data/splits/V2_corpus_thread_splits.csv`.
- A provisional annotation partition: `data/splits/annotation_proposed_splits.csv`. It must not be used for supervised training until the labels are filled and validated.

## What is not ready
- Supervised claim classification, relation extraction, stance or irony models: there are zero labels and only one empty template.
- Inter-annotator agreement: requires two independent filled copies.
