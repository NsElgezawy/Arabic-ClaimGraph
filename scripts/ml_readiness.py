"""ML readiness: leakage checks and deterministic thread-level splits.

Splits are always made at the thread level. When annotation labels are
absent, splits are marked provisional and are NOT presented as supervised
training splits.
"""
from __future__ import annotations

import hashlib
import logging
import math
import random
from collections import Counter, defaultdict, deque
from typing import Any, Dict, List

import pandas as pd

from . import config
from .io_utils import to_number


def _allocate(n: int, ratios: Dict[str, float]) -> Dict[str, int]:
    raw = {k: n * r for k, r in ratios.items()}
    alloc = {k: int(math.floor(v)) for k, v in raw.items()}
    remaining = n - sum(alloc.values())
    order = sorted(raw, key=lambda k: (raw[k] - alloc[k], k), reverse=True)
    for i in range(remaining):
        alloc[order[i % len(order)]] += 1
    if n >= 2 and alloc["validation"] == 0 and alloc["test"] == 0:
        alloc["test"] = 1
        alloc["train"] -= 1
    if n >= 3:
        for split in ("validation", "test"):
            if alloc[split] == 0:
                alloc[split] = 1
                alloc["train"] -= 1
    alloc["train"] = max(alloc["train"], 0)
    return alloc


def assign_thread_splits(threads: pd.DataFrame, strat_cols: List[str],
                         ratios: Dict[str, float], seed: int) -> pd.DataFrame:
    """Deterministic, stratified, thread-level split assignment."""
    work = threads.copy()
    work["_stratum"] = work[strat_cols].astype(str).agg("|".join, axis=1)
    strata: Dict[str, List[str]] = defaultdict(list)
    for tid, key in zip(work["thread_id"], work["_stratum"]):
        strata[key].append(tid)

    assignment: Dict[str, str] = {}
    for key in sorted(strata):
        ids = sorted(strata[key])
        rng = random.Random(f"{seed}|{key}")
        rng.shuffle(ids)
        alloc = _allocate(len(ids), ratios)
        pos = 0
        for split in ("train", "validation", "test"):
            for tid in ids[pos:pos + alloc[split]]:
                assignment[tid] = split
            pos += alloc[split]
        assert pos == len(ids), (key, pos, len(ids), alloc)

    work["split"] = work["thread_id"].map(assignment)
    assert work["split"].notna().all(), "Unassigned threads in split"
    return work.drop(columns=["_stratum"])


def _content_hash(row: pd.Series) -> str:
    text = f"{row.get('title', '')}\u241f{row.get('selftext', '')}"
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _duplicate_threads(data: Dict[str, Any]) -> Dict[str, Any]:
    result = {}
    for version in ("V1", "V2"):
        threads = data[version]["threads"].copy()
        jsonl = data[version]["jsonl_by_id"]
        threads["selftext"] = threads["thread_id"].map(
            lambda t: (jsonl.get(t, {}) or {}).get("selftext", ""))
        threads["_norm_title"] = (threads["title"].astype(str)
                                  .str.replace(r"\s+", " ", regex=True)
                                  .str.strip().str.lower())
        threads["_content_hash"] = threads.apply(_content_hash, axis=1)
        result[version] = {
            "exact_title_duplicates": int(threads["title"].duplicated().sum()),
            "normalized_title_duplicates": int(threads["_norm_title"].duplicated().sum()),
            "title_selftext_hash_duplicates": int(threads["_content_hash"].duplicated().sum()),
            "duplicate_title_groups": int((threads["_norm_title"].value_counts() > 1).sum()),
        }
    return result


def _split_distributions(split_df: pd.DataFrame, data: Dict[str, Any],
                         version: str) -> Dict[str, Any]:
    comments = data[version]["comments"]
    threads = data[version]["threads"]
    meta_cols = ["thread_id", "subreddit"]
    if "year" in threads.columns:
        meta_cols.append("year")
    if "thread_script" in threads.columns:
        meta_cols.append("thread_script")
    if "code_switching" in threads.columns:
        meta_cols.append("code_switching")
    cue_cols = [c for c in ("cue_egy", "cue_lev", "cue_glf", "cue_mag", "cue_msa")
                if c in threads.columns]
    meta = threads[meta_cols + cue_cols].copy()
    if "year" not in meta.columns:
        meta["year"] = pd.to_datetime(threads["created_utc_iso"], utc=True).dt.year
    if cue_cols:
        def _proxy(row):
            vals = {c: row[c] for c in cue_cols}
            best = max(vals, key=lambda k: to_number(pd.Series([vals[k]])).iloc[0])
            return best.replace("cue_", "").upper() if to_number(
                pd.Series([vals[best]])).iloc[0] > 0 else "NONE"
        meta["dialect_proxy"] = meta.apply(_proxy, axis=1)
    else:
        meta["dialect_proxy"] = "n/a"
    merged = split_df[["thread_id", "split"]].merge(meta, on="thread_id", how="left")
    comment_counts = comments.groupby("thread_id").size()
    merged["n_comments"] = merged["thread_id"].map(comment_counts).fillna(0).astype(int)

    dist: Dict[str, Any] = {}
    for split in ("train", "validation", "test"):
        sub = merged[merged["split"] == split]
        dist[split] = {
            "threads": int(len(sub)),
            "comments": int(sub["n_comments"].sum()),
            "years": {str(int(k)): int(v) for k, v in
                      sub["year"].value_counts().sort_index().items()},
            "subreddits": {str(k): int(v) for k, v in
                           sub["subreddit"].value_counts().items()},
            "thread_script": {str(k): int(v) for k, v in
                              sub.get("thread_script", pd.Series(dtype=str))
                              .value_counts().items()},
            "dialect_proxy": {str(k): int(v) for k, v in
                              sub.get("dialect_proxy", pd.Series(dtype=str))
                              .value_counts().items()},
            "code_switching": {str(k): int(v) for k, v in
                               sub.get("code_switching", pd.Series(dtype=str))
                               .value_counts().items()},
        }
    dist["total"] = {
        "threads": int(len(merged)),
        "comments": int(merged["n_comments"].sum()),
    }
    return dist


def _leakage_checks(split_df: pd.DataFrame, data: Dict[str, Any],
                    version: str, relationships: Dict[str, Any]) -> Dict[str, Any]:
    comments = data[version]["comments"]
    split_sets = {s: set(split_df.loc[split_df["split"] == s, "thread_id"])
                  for s in ("train", "validation", "test")}
    thread_overlap = {
        "train_validation": len(split_sets["train"] & split_sets["validation"]),
        "train_test": len(split_sets["train"] & split_sets["test"]),
        "validation_test": len(split_sets["validation"] & split_sets["test"]),
    }
    comment_sets = {
        s: set(comments.loc[comments["thread_id"].isin(ids), "comment_id"])
        for s, ids in split_sets.items()
    }
    comment_overlap = {
        "train_validation": len(comment_sets["train"] & comment_sets["validation"]),
        "train_test": len(comment_sets["train"] & comment_sets["test"]),
        "validation_test": len(comment_sets["validation"] & comment_sets["test"]),
    }
    return {
        "thread_overlap": thread_overlap,
        "comment_overlap": comment_overlap,
        "threads_assigned_once": bool(
            sum(len(v) for v in split_sets.values()) == len(split_df) ==
            len(set(split_df["thread_id"]))),
        "cross_version_shared_threads": relationships["shared_threads"],
        "cross_version_shared_comments": relationships["shared_comment_ids"],
        "cross_version_shared_thread_title_conflicts":
            relationships["shared_thread_title_conflicts"],
        "cross_version_shared_comment_body_conflicts":
            relationships["shared_comment_body_conflicts"],
        "versions_merged": False,
        "note": ("V1 and V2 share thread and comment IDs. They are kept in separate "
                 "split files; merging them without deduplication would leak "
                 "identical threads/comments across splits."),
    }


def build_ml_readiness(data: Dict[str, Any], annotation_result: Dict[str, Any],
                       relationships: Dict[str, Any],
                       logger: logging.Logger) -> Dict[str, Any]:
    result: Dict[str, Any] = {"splits": {}, "distributions": {},
                              "leakage": {}, "duplicates": {},
                              "label_distribution": {}, "readiness": {}}

    for version in ("V1", "V2"):
        threads = data[version]["threads"]
        strat_cols = ["subreddit"]
        if "year" in threads.columns:
            strat_cols.append("year")
        else:
            threads = threads.copy()
            threads["year"] = pd.to_datetime(threads["created_utc_iso"], utc=True).dt.year
            strat_cols.append("year")
        split_df = assign_thread_splits(threads, strat_cols,
                                        config.SPLIT_RATIOS, config.SEED)
        result["splits"][version] = split_df
        result["distributions"][version] = _split_distributions(split_df, data, version)
        result["leakage"][version] = _leakage_checks(split_df, data, version, relationships)
        result["duplicates"][version] = _duplicate_threads(data)[version]
        logger.info("%s splits: %s", version,
                    {s: int((split_df['split'] == s).sum())
                     for s in ('train', 'validation', 'test')})

    # Annotation-sheet proposed split (provisional; labels are empty).
    ann = data["annotation"].copy()
    ann_threads = ann[["thread_id", "subreddit", "year"]].copy()
    ann_split = assign_thread_splits(ann_threads, ["subreddit", "year"],
                                     config.SPLIT_RATIOS, config.SEED)
    result["splits"]["annotation"] = ann_split

    # Label distribution across splits (currently zero everywhere).
    labeled = annotation_result["labeled_threads"]
    label_dist: Dict[str, Any] = {}
    for split in ("train", "validation", "test"):
        ids = set(ann_split.loc[ann_split["split"] == split, "thread_id"])
        sub = ann[ann["thread_id"].isin(ids)]
        unit_types = Counter()
        for i in range(1, 7):
            col = f"u{i}_type"
            if col in sub.columns:
                unit_types.update(sub[col].astype(str).str.strip()
                                  .loc[lambda s: s != ""].tolist())
        label_dist[split] = {
            "threads": int(len(sub)),
            "labeled_threads": int(labeled),
            "unit_type_counts": dict(unit_types),
            "total_units": int(sum(unit_types.values())),
        }
    result["label_distribution"] = {
        "per_split": label_dist,
        "labels_available": labeled > 0,
        "note": ("All unit/label columns are empty in annotation_sheet.csv, so no "
                 "label distribution can be reported and no supervised split is valid."
                 if labeled == 0 else "Labels present."),
    }

    result["readiness"] = {
        "corpus_integrity": "READY WITH WARNINGS",
        "supervised_ml": "NOT READY",
        "reasons": [
            f"Annotation sheet has {labeled}/400 labeled threads; all unit, stance, "
            "irony, dialect and key-point columns are empty.",
            "Only one empty annotation template exists; the guide requires two "
            "independent annotator copies before agreement can be computed.",
            "Splits provided are thread-level and usable for annotation sampling or "
            "self-supervised work, not for supervised claim/relation/stance training.",
            f"V1 and V2 share {relationships['shared_threads']} threads and "
            f"{relationships['shared_comment_ids']} comment IDs; versions must not be "
            "merged without deduplication.",
        ],
    }
    logger.info("ML readiness: corpus=%s supervised=%s",
                result["readiness"]["corpus_integrity"],
                result["readiness"]["supervised_ml"])
    return result
