# Data Directory

> **Dataset contents are intentionally not committed to this repository.**
> The underlying discussion data is Reddit content. No explicit permission or
> license covering redistribution has been confirmed for this project, so the
> actual data files are excluded from GitHub until that is resolved. Do not
> commit them, upload them, or attach them to issues/PRs.

This file documents the required data layout and how to restore it locally.
The pipeline reads the **original** source files from `data/V1/` and
`data/V2/` (see `scripts/config.py`), and writes derived outputs into the
other subdirectories.

## Required layout

```text
data/
├── README.md                      # this file (committed)
├── V1/                            # original V1 source files (not committed)
│   ├── arabic-reddit-comments.csv.txt
│   ├── threads-e57428d8.csv.txt
│   └── arabic-reddit-threads.jsonl.txt
├── V2/                            # original V2 source files (not committed)
│   ├── arabic-reddit-comments-v2.csv.txt
│   ├── arabic-reddit-threads-v2.csv.txt
│   ├── arabic-reddit-threads-v2.jsonl.txt
│   └── annotation_sheet-de5c1448.csv.txt
├── raw/                           # generated verified copies (not committed)
├── processed/                     # generated parsed tables (not committed)
├── clean/                         # generated clean datasets (not committed)
├── annotations/                   # generated normalised sheet (not committed)
├── splits/                        # generated thread-level splits (not committed)
└── quarantine/                    # generated invalid-record lists (not committed)
```

The `.txt` suffix on the original filenames is part of the names expected by
`scripts/config.py`; the files themselves are valid UTF-8 CSV/JSONL.

## Expected original files and checksums

These SHA-256 values come from the last audit run and are the values used to
verify the copies in `data/raw/`. Confirm them after restoring the data.

| Version | File | Bytes | SHA-256 |
|---|---|---|---|
| V1 | `arabic-reddit-comments.csv.txt` | 11,449,946 | `7a5d177212fab78a6ad1191f4c5c21b6ad08443bb6fe3fb8fbc4c8258a6f2450` |
| V1 | `threads-e57428d8.csv.txt` | 145,774 | `8529944a1d63bf3bfd38ec21d2e61199bb2a133c7cefc6ad808c2df3c8971367` |
| V1 | `arabic-reddit-threads.jsonl.txt` | 16,434,836 | `9503744fe3c70c8e57ed766e4535079556983e7b1b949fbd084d5b689731fe45` |
| V2 | `arabic-reddit-comments-v2.csv.txt` | 10,944,373 | `7fc9699550936a16c3ad4cdcab86686e9e038180a0b8c7bb0421b9dca00dc67b` |
| V2 | `arabic-reddit-threads-v2.csv.txt` | 200,196 | `9115ccb90c7d928b7453cdb726ef82e90f56d52578cfa905da272199aee17802` |
| V2 | `arabic-reddit-threads-v2.jsonl.txt` | 17,084,637 | `8f9d48ccd9d23674d7b9c479f0ece8632ab5b7dc6b22ba31e359ecb385c01299` |
| V2 | `annotation_sheet-de5c1448.csv.txt` | 1,569,999 | `a197ea383603105d436dd713b83d032a640c2313575486871936fcf01c8d1228` |

## What is present in this handoff folder

The original `data/V1/` and `data/V2/` directories were **not** included in
the handoff folder. The only dataset files present locally are the verified
copies under `data/raw/`:

```text
data/raw/V1/arabic-reddit-comments.csv
data/raw/V1/threads.csv
data/raw/V1/arabic-reddit-threads.jsonl
data/raw/V2/arabic-reddit-comments-v2.csv
data/raw/V2/arabic-reddit-threads-v2.csv
data/raw/V2/arabic-reddit-threads-v2.jsonl
data/raw/V2/annotation_sheet.csv
```

`data/raw/manifest.json` records that these copies match the originals
byte-for-byte. To make `python scripts/run_data_audit.py` run again, restore
the original files into `data/V1/` and `data/V2/` with the exact filenames
listed above (for example by copying the verified `data/raw/` files and
restoring the `.txt` names). `--skip-raw-copy` only skips refreshing
`data/raw/`; it does **not** change where the pipeline reads its inputs.

## Version policy

- **V2 is the primary dataset.**
- **V1 is kept separate** and is not merged into V2.
- V1 and V2 overlap (401 shared thread IDs and 16,199 shared comment IDs), so
  they must not be combined into one split without deduplication.

## Annotation status

`data/annotations/annotation_sheet_normalized.csv` is a derived copy of the
V2 annotation template. It contains **400 threads and 0 labels**. The project
requires two independent annotators to fill separate copies before labels or
inter-annotator agreement can be validated.

## Generated outputs

Running the audit regenerates `data/raw/`, `data/processed/`, `data/clean/`,
`data/annotations/`, `data/splits/`, `data/quarantine/` and the reports under
`reports/`. These outputs are reproducible from the source data with seed
`42` and must not be committed while the data is unlicensed.

## Privacy and licensing notes

- Reddit content is subject to Reddit's terms and content policy. Confirm that
  the project has the necessary permission/ethics approval before publishing
  any thread text, comment text, annotation sheet rows, or excerpt material.
- Author identifiers in the source data are hashed, but the raw text can still
  contain personal or sensitive information.
- Never commit `.env` files, API keys, passwords, tokens, or credentials.
