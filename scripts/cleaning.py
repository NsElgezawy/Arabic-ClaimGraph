"""Build processed, clean and quarantine datasets from the audit results.

Raw files are never modified. Every transformation is deterministic and
recorded in a manifest. Hard-invalid records are quarantined with explicit
reasons; uncertain records (orphans, unverifiable depth) are retained and
flagged, never silently dropped.
"""
from __future__ import annotations

import hashlib
import json
import logging
from typing import Any, Dict, List

import pandas as pd

from . import config
from .annotation_validation import normalize_annotation
from .io_utils import sha256_file, sha256_text, write_csv, write_json, write_jsonl, write_text
from .text_analysis import analyze_texts, normalize_text


def _tree_flags(comments: pd.DataFrame, tree: Dict[str, Any]) -> pd.DataFrame:
    missing = set(tree["missing_parent_ids"])
    wrong = set(tree["wrong_thread_ref_ids"])
    unreachable = set(tree["unreachable_ids"])
    depth_mismatch = set(tree["depth_mismatch_ids"])
    cycles = {cid for cyc in tree["cycles"] for cid in cyc}
    computed = tree["computed_depths"]

    status = []
    for cid in comments["comment_id"]:
        if cid in cycles:
            status.append("cycle")
        elif cid in wrong:
            status.append("wrong_thread_ref")
        elif cid in missing:
            status.append("missing_parent")
        elif cid in depth_mismatch:
            status.append("depth_mismatch")
        elif cid in unreachable:
            status.append("unreachable")
        else:
            status.append("ok")
    flags = pd.DataFrame({
        "tree_status": status,
        "parent_missing": comments["comment_id"].isin(missing),
        "parent_wrong_thread": comments["comment_id"].isin(wrong),
        "depth_verified": comments["comment_id"].isin(computed.keys()),
        "depth_computed": comments["comment_id"].map(computed),
        "unreachable": comments["comment_id"].isin(unreachable),
        "in_cycle": comments["comment_id"].isin(cycles),
    })
    return flags


def build_processed(data: Dict[str, Any], tree: Dict[str, Any],
                    quality: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
    processed: Dict[str, Any] = {}
    manifest: Dict[str, Any] = {"processed": [], "inputs": {}, "seed": config.SEED}
    for version in ("V1", "V2"):
        src = config.SOURCES[version]
        manifest["inputs"][version] = {
            key: {"path": str(path), "sha256": sha256_file(path)}
            for key, path in src.items()
        }
        comments = data[version]["comments"].copy()
        threads = data[version]["threads"].copy()
        jsonl_by_id = data[version]["jsonl_by_id"]

        # Derived text fields (original body is preserved verbatim).
        text_fields = analyze_texts(comments["body"])
        text_fields = text_fields.add_prefix("derived_")
        comments_out = pd.concat([comments.reset_index(drop=True),
                                  text_fields.reset_index(drop=True)], axis=1)
        created = pd.to_datetime(pd.to_numeric(comments["created_utc"], errors="coerce"),
                                 unit="s", utc=True, errors="coerce")
        comments_out["comment_year"] = created.dt.year

        flags = _tree_flags(comments, tree[version]).reset_index(drop=True)
        comments_out = pd.concat([comments_out.reset_index(drop=True),
                                  flags.reset_index(drop=True)], axis=1)
        comments_out["retained_clean"] = True

        # Thread derived fields.
        threads_out = threads.copy()
        threads_out["selftext"] = threads_out["thread_id"].map(
            lambda t: (jsonl_by_id.get(t, {}) or {}).get("selftext", ""))
        if "year" not in threads_out.columns:
            threads_out["year"] = pd.to_datetime(
                threads_out["created_utc_iso"], errors="coerce", utc=True).dt.year
        thread_text = (threads_out["title"].astype(str) + " " +
                       threads_out["selftext"].astype(str))
        tfields = analyze_texts(thread_text).add_prefix("derived_")
        threads_out = pd.concat([threads_out.reset_index(drop=True),
                                 tfields.reset_index(drop=True)], axis=1)
        threads_out["n_comments_actual"] = threads_out["thread_id"].map(
            comments.groupby("thread_id").size()).fillna(0).astype(int)
        threads_out["has_comments"] = threads_out["n_comments_actual"] > 0
        threads_out["title_normalized"] = threads_out["title"].map(normalize_text)
        threads_out["thread_text_normalized"] = thread_text.map(normalize_text)

        processed[version] = {"comments": comments_out, "threads": threads_out}
        cpath = config.PROCESSED / f"{version}_comments.csv"
        tpath = config.PROCESSED / f"{version}_threads.csv"
        write_csv(comments_out, cpath)
        write_csv(threads_out, tpath)
        manifest["processed"].append({"path": str(cpath), "rows": len(comments_out),
                                      "sha256": sha256_file(cpath)})
        manifest["processed"].append({"path": str(tpath), "rows": len(threads_out),
                                      "sha256": sha256_file(tpath)})
        logger.info("Wrote processed %s: %d comments, %d threads",
                    version, len(comments_out), len(threads_out))

    # Orphan report.
    orphan_path = config.PROCESSED / "orphan_records.csv"
    write_csv(tree["orphan_records"], orphan_path)
    manifest["processed"].append({"path": str(orphan_path),
                                  "rows": len(tree["orphan_records"]),
                                  "sha256": sha256_file(orphan_path)})

    # Annotation normalised copy.
    ann_norm = normalize_annotation(data["annotation"])
    ann_path = config.ANNOTATIONS / "annotation_sheet_normalized.csv"
    write_csv(ann_norm, ann_path)
    manifest["processed"].append({"path": str(ann_path), "rows": len(ann_norm),
                                  "sha256": sha256_file(ann_path)})

    processed["manifest"] = manifest
    return processed


def build_clean(data: Dict[str, Any], processed: Dict[str, Any],
                quality: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
    result: Dict[str, Any] = {"versions": {}, "quarantine": {}}
    manifest: Dict[str, Any] = {"clean": [], "seed": config.SEED}

    for version in ("V1", "V2"):
        comments = processed[version]["comments"].copy()
        threads = processed[version]["threads"].copy()
        quarantine = quality["quarantine"][version].copy()

        bad_comment_ids = set(quarantine.loc[
            quarantine["record_type"] == "comment", "id"])
        bad_thread_ids = set(quarantine.loc[
            quarantine["record_type"] == "thread", "id"])

        # Comments whose parent thread is quarantined are also quarantined.
        extra = comments[comments["thread_id"].isin(bad_thread_ids)].copy()
        if len(extra):
            extra_rows = pd.DataFrame({
                "record_type": "comment", "version": version,
                "id": extra["comment_id"], "thread_id": extra["thread_id"],
                "reasons": "parent_thread_quarantined",
            })
            quarantine = pd.concat([quarantine, extra_rows], ignore_index=True)
            bad_comment_ids |= set(extra["comment_id"])

        comments["retained_clean"] = ~comments["comment_id"].isin(bad_comment_ids)
        threads["retained_clean"] = ~threads["thread_id"].isin(bad_thread_ids)

        clean_comments = comments[comments["retained_clean"]].copy()
        clean_threads = threads[threads["retained_clean"]].copy()

        qpath = config.QUARANTINE / f"{version}_invalid_records.csv"
        write_csv(quarantine, qpath)

        out_dir = config.CLEAN / version
        out_dir.mkdir(parents=True, exist_ok=True)
        cpath = out_dir / "clean_comments.csv"
        tpath = out_dir / "clean_threads.csv"
        jpath = out_dir / "clean_threads.jsonl"
        write_csv(clean_comments, cpath)
        write_csv(clean_threads, tpath)

        # Rebuild nested JSONL preserving original IDs, parents and raw text.
        clean_ids = set(clean_comments["comment_id"])
        raw_by_thread = {t["thread_id"]: t for t in data[version]["threads_jsonl"]}
        nested_records: List[Dict[str, Any]] = []
        for tid in clean_threads["thread_id"]:
            original = raw_by_thread.get(tid)
            if original is None:
                continue
            record = dict(original)
            record["comments"] = [c for c in original.get("comments", [])
                                  if c.get("id") in clean_ids]
            nested_records.append(record)
        write_jsonl(nested_records, jpath)

        for p in (qpath, cpath, tpath, jpath):
            manifest["clean"].append({"path": str(p), "sha256": sha256_file(p)})

        result["versions"][version] = {
            "clean_comments": int(len(clean_comments)),
            "clean_threads": int(len(clean_threads)),
            "quarantined_comments": int(len(bad_comment_ids)),
            "quarantined_threads": int(len(bad_thread_ids)),
            "quarantine_rows": int(len(quarantine)),
            "comments_with_missing_parent": int(clean_comments["parent_missing"].sum()),
            "unreachable_comments": int(clean_comments["unreachable"].sum()),
            "depth_unverifiable": int((~clean_comments["depth_verified"]).sum()),
        }
        result["quarantine"][version] = quarantine
        logger.info("Clean %s: %d comments, %d threads, %d quarantined rows",
                    version, len(clean_comments), len(clean_threads), len(quarantine))

    result["manifest"] = manifest
    return result


def write_quarantine_readme(quality: Dict[str, Any], clean: Dict[str, Any]) -> None:
    lines = [
        "# Quarantine",
        "",
        "Records in this folder are hard-invalid according to the audit rules.",
        "They are copied here with explicit reasons and are excluded from "
        "`data/clean/`. No source file was modified.",
        "",
        "Rules:",
        "- empty required field (thread_id, comment_id, parent_id, body)",
        "- non-numeric depth / score / created_utc",
        "- negative depth",
        "- created_utc outside 2005-2027",
        "- comment referencing a thread absent from the thread table",
        "- duplicate comment_id (first occurrence retained)",
        "- invalid thread created_utc_iso",
        "- comment whose parent thread is quarantined",
        "",
        "Uncertain but valid records (orphans with deleted parents, unverifiable "
        "depth) are NOT quarantined; they remain in `data/clean/` with flags.",
        "",
        "## Counts",
        "",
        "| Version | Quarantine rows | Quarantined comments | Quarantined threads |",
        "|---|---|---|---|",
    ]
    for version in ("V1", "V2"):
        v = clean["versions"][version]
        lines.append(f"| {version} | {v['quarantine_rows']} | "
                     f"{v['quarantined_comments']} | {v['quarantined_threads']} |")
    lines.append("")
    write_text("\n".join(lines), config.QUARANTINE / "README.md")
