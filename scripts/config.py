"""Central configuration for the Arabic ClaimGraph data audit.

All paths are derived from the repository root so the pipeline is
reproducible regardless of the current working directory.
"""
from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
RAW = DATA / "raw"
PROCESSED = DATA / "processed"
CLEAN = DATA / "clean"
ANNOTATIONS = DATA / "annotations"
SPLITS = DATA / "splits"
QUARANTINE = DATA / "quarantine"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"

# Original, read-only dataset locations (never modified).
ORIGINAL = {
    "V1": DATA / "V1",
    "V2": DATA / "V2",
}

# Canonical source files. Keys are stable logical names used by the pipeline.
SOURCES = {
    "V1": {
        "comments_csv": ORIGINAL["V1"] / "arabic-reddit-comments.csv.txt",
        "threads_csv": ORIGINAL["V1"] / "threads-e57428d8.csv.txt",
        "threads_jsonl": ORIGINAL["V1"] / "arabic-reddit-threads.jsonl.txt",
    },
    "V2": {
        "comments_csv": ORIGINAL["V2"] / "arabic-reddit-comments-v2.csv.txt",
        "threads_csv": ORIGINAL["V2"] / "arabic-reddit-threads-v2.csv.txt",
        "threads_jsonl": ORIGINAL["V2"] / "arabic-reddit-threads-v2.jsonl.txt",
        "annotation_sheet": ORIGINAL["V2"] / "annotation_sheet-de5c1448.csv.txt",
    },
}

# Human-readable names for the raw copies stored under data/raw/<version>/.
RAW_COPIES = {
    "V1": {
        "comments_csv": "arabic-reddit-comments.csv",
        "threads_csv": "threads.csv",
        "threads_jsonl": "arabic-reddit-threads.jsonl",
    },
    "V2": {
        "comments_csv": "arabic-reddit-comments-v2.csv",
        "threads_csv": "arabic-reddit-threads-v2.csv",
        "threads_jsonl": "arabic-reddit-threads-v2.jsonl",
        "annotation_sheet": "annotation_sheet.csv",
    },
}

# ---------------------------------------------------------------------------
# Schema definitions (used for type validation and documentation)
# ---------------------------------------------------------------------------
SCHEMAS = {
    "V1_comments": {
        "thread_id": "str", "subreddit": "str", "comment_id": "str",
        "parent_id": "str", "depth": "int", "body": "str", "score": "int",
        "created_utc": "int", "script": "str", "author_hash": "str",
    },
    "V1_threads": {
        "thread_id": "str", "subreddit": "str", "title": "str",
        "created_utc_iso": "datetime", "score": "int",
        "num_comments_reported": "int", "num_comments_collected": "int",
        "permalink": "str", "thread_script": "str", "flair": "str?",
    },
    "V2_comments": {
        "thread_id": "str", "subreddit": "str", "year": "int",
        "comment_id": "str", "parent_id": "str", "depth": "int",
        "body": "str", "score": "int", "created_utc": "int",
        "script": "str", "ar_ratio": "float", "words": "int",
        "len_bucket": "str", "author_hash": "str",
    },
    "V2_threads": {
        "thread_id": "str", "subreddit": "str", "year": "int",
        "title": "str", "created_utc_iso": "datetime", "score": "int",
        "num_comments_reported": "int", "num_comments_collected": "int",
        "permalink": "str", "thread_script": "str",
        "thread_ar_ratio": "float", "code_switching": "bool",
        "max_depth": "int", "words": "int", "len_bucket": "str",
        "flair": "str?", "cue_egy": "int", "cue_lev": "int",
        "cue_glf": "int", "cue_mag": "int", "cue_msa": "int",
    },
}

# Annotation codebook categories (from annotation_guide.pdf / Appendix A).
UNIT_TYPES = ["EXP", "COR", "OPN", "EXM", "XPR", "ADV"]
STANCES = ["SUP", "DIS", "NEU"]
DIALECTS = ["EGY", "LEV", "GLF", "MAG", "MSA", "MIX"]
IRONY_VALUES = [0, 1]

# ---------------------------------------------------------------------------
# Analysis constants
# ---------------------------------------------------------------------------
SEED = 42
SPLIT_RATIOS = {"train": 0.70, "validation": 0.15, "test": 0.15}
ARABIC_SHARE_MIXED_LOW = 0.20
ARABIC_SHARE_MIXED_HIGH = 0.80

# Required non-null fields per record type.
REQUIRED_COMMENT_FIELDS = ["thread_id", "comment_id", "parent_id", "body"]
REQUIRED_THREAD_FIELDS = ["thread_id", "subreddit", "title", "created_utc_iso"]

# Numeric fields that must be coercible.
COMMENT_NUMERIC = ["depth", "score", "created_utc"]
THREAD_NUMERIC = ["score", "num_comments_reported", "num_comments_collected"]


def ensure_directories() -> None:
    """Create every output directory used by the pipeline."""
    for path in (
        RAW, PROCESSED, CLEAN, ANNOTATIONS, SPLITS, QUARANTINE,
        REPORTS, FIGURES,
        RAW / "V1", RAW / "V2",
    ):
        path.mkdir(parents=True, exist_ok=True)
