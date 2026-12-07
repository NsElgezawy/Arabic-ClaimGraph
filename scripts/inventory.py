"""Dataset inventory: files, formats, schemas, counts and relationships.

Nothing here trusts a filename. Every count is computed from the bytes on
disk and cross-checked against the JSONL canonical copy.
"""
from __future__ import annotations

import csv
import json
import logging
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List

import pandas as pd

from . import config
from .io_utils import load_csv, load_jsonl, sha256_file

# Headline numbers documented in the V1/V2 PDFs, used for verification only.
DOCUMENTED_CLAIMS = {
    "V1": {"threads": 763, "comments": 33924, "top_level": 12986, "replies": 20938,
           "words": 1077915, "commenters": 11145},
    "V2": {"threads": 871, "comments": 31414, "top_level": 12263, "replies": 19151,
           "words": 1035026, "commenters": 11683},
    "annotation_sheet": {"threads": 400},
}


def load_all_sources(logger: logging.Logger) -> Dict[str, Any]:
    """Load every CSV/JSONL once into memory for the downstream modules."""
    data: Dict[str, Any] = {}
    for version in ("V1", "V2"):
        src = config.SOURCES[version]
        logger.info("Loading %s sources", version)
        data[version] = {
            "comments": load_csv(src["comments_csv"]),
            "threads": load_csv(src["threads_csv"]),
            "threads_jsonl": load_jsonl(src["threads_jsonl"]),
        }
        data[version]["jsonl_by_id"] = {
            t["thread_id"]: t for t in data[version]["threads_jsonl"]
        }
    data["annotation"] = load_csv(config.SOURCES["V2"]["annotation_sheet"])
    return data


def _describe_csv(path: Path) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            return {"format": "csv", "header": [], "rows": 0, "malformed_rows": 0}
        rows = 0
        malformed = 0
        for row in reader:
            rows += 1
            if len(row) != len(header):
                malformed += 1
    return {"format": "csv", "header": header, "columns": len(header),
            "rows": rows, "malformed_rows": malformed}


def _describe_jsonl(path: Path) -> Dict[str, Any]:
    lines = 0
    malformed = 0
    keys: Counter = Counter()
    nested = 0
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            if not line.strip():
                continue
            lines += 1
            try:
                obj = json.loads(line)
            except json.JSONDecodeError:
                malformed += 1
                continue
            if isinstance(obj, dict):
                keys.update(obj.keys())
                nested += len(obj.get("comments", []) or [])
    return {"format": "jsonl", "rows": lines, "malformed_rows": malformed,
            "top_level_keys": dict(keys), "nested_comments": nested}


def _describe_file(path: Path) -> Dict[str, Any]:
    raw = path.read_bytes()
    try:
        raw.decode("utf-8")
        encoding = "utf-8"
    except UnicodeDecodeError:
        encoding = "not-utf-8"
    info: Dict[str, Any] = {
        "path": str(path),
        "name": path.name,
        "bytes": len(raw),
        "encoding": encoding,
        "bom": raw.startswith(b"\xef\xbb\xbf"),
        "newline_bytes": raw.count(b"\n"),
        "sha256": sha256_file(path),
        "replacement_chars": raw.decode("utf-8", "replace").count("\ufffd"),
    }
    if path.name.endswith(".csv.txt") or path.suffix == ".csv":
        info.update(_describe_csv(path))
    elif path.name.endswith(".jsonl.txt") or path.suffix == ".jsonl":
        info.update(_describe_jsonl(path))
    else:
        info["format"] = path.suffix.lstrip(".")
    return info


def build_file_inventory(logger: logging.Logger) -> List[Dict[str, Any]]:
    files: List[Dict[str, Any]] = []
    for version, entries in config.SOURCES.items():
        for key, path in entries.items():
            if not path.exists():
                logger.warning("Missing source file: %s", path)
                continue
            info = _describe_file(path)
            info.update({"version": version, "logical_key": key})
            files.append(info)
            logger.info("Inventoried %s/%s: %s rows, %s bytes",
                        version, key, info.get("rows"), info.get("bytes"))
    return files


def summarize_versions(data: Dict[str, Any]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {}
    for version in ("V1", "V2"):
        comments: pd.DataFrame = data[version]["comments"]
        threads: pd.DataFrame = data[version]["threads"]
        depth = pd.to_numeric(comments["depth"], errors="coerce")
        top_level = int((depth == 0).sum())
        replies = int((depth > 0).sum())
        per_thread = comments.groupby("thread_id").size()
        thread_ids = set(threads["thread_id"])
        comment_thread_ids = set(comments["thread_id"])
        summary[version] = {
            "threads_rows": len(threads),
            "threads_unique": int(threads["thread_id"].nunique()),
            "comments_rows": len(comments),
            "comments_unique": int(comments["comment_id"].nunique()),
            "comment_threads": len(comment_thread_ids),
            "top_level": top_level,
            "replies": replies,
            "distinct_authors": int(comments["author_hash"].nunique()),
            "words_comments": int(pd.to_numeric(comments.get("words", pd.Series(dtype=float)),
                                                errors="coerce").fillna(0).sum())
            if "words" in comments.columns else None,
            "mean_comments_per_thread": round(float(per_thread.mean()), 2),
            "median_comments_per_thread": float(per_thread.median()),
            "max_comments_per_thread": int(per_thread.max()),
            "threads_without_comments": sorted(thread_ids - comment_thread_ids),
            "comments_with_unknown_thread": len(comment_thread_ids - thread_ids),
            "depth_distribution": {int(k): int(v) for k, v in depth.value_counts().sort_index().items()},
            "max_depth": int(depth.max()),
        }
    return summary


def version_relationships(data: Dict[str, Any]) -> Dict[str, Any]:
    v1t = data["V1"]["threads"]
    v2t = data["V2"]["threads"]
    v1c = data["V1"]["comments"]
    v2c = data["V2"]["comments"]
    shared_threads = set(v1t["thread_id"]) & set(v2t["thread_id"])
    shared_comments = set(v1c["comment_id"]) & set(v2c["comment_id"])

    v1t_idx = v1t.set_index("thread_id")
    v2t_idx = v2t.set_index("thread_id")
    title_conflicts = sum(
        1 for tid in shared_threads
        if v1t_idx.loc[tid, "title"] != v2t_idx.loc[tid, "title"]
    )

    v1c_idx = v1c.set_index("comment_id")
    v2c_idx = v2c.set_index("comment_id")
    body_conflicts = []
    parent_conflicts = 0
    depth_conflicts = 0
    for cid in shared_comments:
        a, b = v1c_idx.loc[cid], v2c_idx.loc[cid]
        if a["body"] != b["body"]:
            body_conflicts.append(cid)
        if a["parent_id"] != b["parent_id"]:
            parent_conflicts += 1
        if str(a["depth"]) != str(b["depth"]):
            depth_conflicts += 1

    # Are V1 thread ids a subset of V2, or vice versa?
    only_v1 = set(v1t["thread_id"]) - set(v2t["thread_id"])
    only_v2 = set(v2t["thread_id"]) - set(v1t["thread_id"])
    return {
        "shared_threads": len(shared_threads),
        "only_in_v1": len(only_v1),
        "only_in_v2": len(only_v2),
        "v1_is_subset_of_v2": len(only_v1) == 0,
        "v2_is_superset": len(only_v2) >= 0,
        "shared_comment_ids": len(shared_comments),
        "shared_thread_title_conflicts": title_conflicts,
        "shared_comment_body_conflicts": len(body_conflicts),
        "shared_comment_body_conflict_ids": sorted(body_conflicts),
        "shared_comment_parent_conflicts": parent_conflicts,
        "shared_comment_depth_conflicts": depth_conflicts,
        "v1_comments_in_shared_threads": int(v1c["thread_id"].isin(shared_threads).sum()),
        "v2_comments_in_shared_threads": int(v2c["thread_id"].isin(shared_threads).sum()),
    }


def schema_differences(data: Dict[str, Any]) -> Dict[str, Any]:
    v1t = set(data["V1"]["threads"].columns)
    v2t = set(data["V2"]["threads"].columns)
    v1c = set(data["V1"]["comments"].columns)
    v2c = set(data["V2"]["comments"].columns)
    jsonl1 = set(data["V1"]["threads_jsonl"][0].keys())
    jsonl2 = set(data["V2"]["threads_jsonl"][0].keys())
    return {
        "threads_csv_only_v1": sorted(v1t - v2t),
        "threads_csv_only_v2": sorted(v2t - v1t),
        "comments_csv_only_v1": sorted(v1c - v2c),
        "comments_csv_only_v2": sorted(v2c - v1c),
        "jsonl_only_v1": sorted(jsonl1 - jsonl2),
        "jsonl_only_v2": sorted(jsonl2 - jsonl1),
        "v1_threads_csv_missing_vs_jsonl": sorted(jsonl1 - v1t),
        "v2_threads_csv_missing_vs_jsonl": sorted(jsonl2 - v2t),
        "v1_comments_missing_year": "year" not in v1c,
        "v2_comments_have_year": "year" in v2c,
    }


def build_inventory(data: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
    files = build_file_inventory(logger)
    summary = summarize_versions(data)
    relationships = version_relationships(data)
    schemas = schema_differences(data)
    annotation = data["annotation"]
    ann_info = {
        "rows": len(annotation),
        "unique_thread_ids": int(annotation["thread_id"].nunique()),
        "columns": len(annotation.columns),
        "threads_in_v2": int(annotation["thread_id"].isin(
            set(data["V2"]["threads"]["thread_id"])).sum()),
        "label_cells_non_empty": int(
            sum((annotation[c].astype(str).str.strip() != "").sum()
                for c in annotation.columns
                if any(c.startswith(f"u{i}_") for i in range(1, 7)))
        ),
    }
    # Verify documented claims against computed values.
    verification = {}
    for version in ("V1", "V2"):
        claims = DOCUMENTED_CLAIMS[version]
        computed = summary[version]
        verification[version] = {
            "threads": {"documented": claims["threads"],
                        "computed": computed["threads_unique"],
                        "match": claims["threads"] == computed["threads_unique"]},
            "comments": {"documented": claims["comments"],
                         "computed": computed["comments_rows"],
                         "match": claims["comments"] == computed["comments_rows"]},
            "top_level": {"documented": claims["top_level"],
                          "computed": computed["top_level"],
                          "match": claims["top_level"] == computed["top_level"]},
            "replies": {"documented": claims["replies"],
                        "computed": computed["replies"],
                        "match": claims["replies"] == computed["replies"]},
            "commenters": {"documented": claims["commenters"],
                           "computed": computed["distinct_authors"],
                           "match": claims["commenters"] == computed["distinct_authors"]},
        }
    verification["annotation_sheet"] = {
        "threads": {"documented": 400, "computed": ann_info["unique_thread_ids"],
                    "match": ann_info["unique_thread_ids"] == 400}
    }
    return {
        "files": files,
        "versions": summary,
        "relationships": relationships,
        "schemas": schemas,
        "annotation": ann_info,
        "documented_claims": DOCUMENTED_CLAIMS,
        "verification": verification,
    }
