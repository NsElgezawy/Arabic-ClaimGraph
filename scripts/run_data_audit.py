"""Arabic ClaimGraph data audit entry point.

Run with:
    python scripts/run_data_audit.py

The pipeline audits first, then produces derived/clean datasets. Original
files are never modified.
"""
from __future__ import annotations

import argparse
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path

# Allow both `python scripts/run_data_audit.py` and `python -m scripts.run_data_audit`.
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts import (annotation_validation, cleaning, config, inventory,
                         io_utils, ml_readiness, quality_audit, report_writer,
                         statistics_report, tree_validation)
else:
    from . import (annotation_validation, cleaning, config, inventory,
                   io_utils, ml_readiness, quality_audit, report_writer,
                   statistics_report, tree_validation)

import numpy as np
import pandas as pd


def _native(obj):
    """Recursively convert numpy/pandas scalars to JSON-native types."""
    if isinstance(obj, dict):
        return {str(k): _native(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_native(v) for v in obj]
    if isinstance(obj, set):
        return sorted(_native(v) for v in obj)
    if isinstance(obj, np.integer):
        return int(obj)
    if isinstance(obj, np.floating):
        return float(obj)
    if isinstance(obj, np.bool_):
        return bool(obj)
    if isinstance(obj, (pd.Timestamp, datetime)):
        return obj.isoformat()
    return obj


def _write_splits(ml, data, logger):
    config.SPLITS.mkdir(parents=True, exist_ok=True)
    written = []
    for version in ("V1", "V2"):
        split_df = ml["splits"][version].copy()
        comments = data[version]["comments"]
        split_df["n_comments"] = split_df["thread_id"].map(
            comments.groupby("thread_id").size()).fillna(0).astype(int)
        cols = [c for c in ("thread_id", "subreddit", "year", "split",
                            "n_comments") if c in split_df.columns]
        path = config.SPLITS / f"{version}_corpus_thread_splits.csv"
        io_utils.write_csv(split_df[cols], path)
        written.append(path)
    ann = ml["splits"]["annotation"].copy()
    path = config.SPLITS / "annotation_proposed_splits.csv"
    io_utils.write_csv(ann[["thread_id", "subreddit", "year", "split"]], path)
    written.append(path)

    manifest = {
        "seed": config.SEED,
        "ratios": config.SPLIT_RATIOS,
        "level": "thread",
        "label_distribution": ml["label_distribution"],
        "distributions": ml["distributions"],
        "leakage": ml["leakage"],
        "readiness": ml["readiness"],
        "files": [{"path": str(p), "sha256": io_utils.sha256_file(p)} for p in written],
    }
    io_utils.write_json(_native(manifest), config.SPLITS / "split_manifest.json")
    logger.info("Wrote %d split files", len(written))


def _write_summary(inventory, quality, tree, annotation, ml, clean):
    tree_summary = {}
    for v in ("V1", "V2"):
        t = tree[v]
        tree_summary[v] = {
            k: t[k] for k in (
                "n_threads", "n_threads_with_comments", "n_comments", "n_roots",
                "n_replies", "n_missing_parent", "n_orphan_threads",
                "n_wrong_thread_ref", "n_invalid_prefix", "n_self_parent",
                "n_cycles", "n_depth_mismatch", "n_depth_unverifiable",
                "n_unreachable", "n_unreachable_threads", "n_root_not_depth0",
                "n_depth0_not_root", "n_threads_without_root", "max_depth",
                "depth_distribution",
            )
        }
    payload = {
        "run": {
            "timestamp_utc": datetime.now(timezone.utc).isoformat(),
            "python": platform.python_version(),
            "seed": config.SEED,
            "root": str(config.ROOT),
        },
        "files": [{
            "version": f.get("version"), "key": f.get("logical_key"),
            "name": f["name"], "format": f.get("format"), "rows": f.get("rows"),
            "columns": f.get("columns"), "bytes": f["bytes"],
            "encoding": f.get("encoding"), "sha256": f["sha256"],
        } for f in inventory["files"]],
        "versions": inventory["versions"],
        "relationships": inventory["relationships"],
        "verification": inventory["verification"],
        "quality": quality["summary"],
        "tree": tree_summary,
        "annotation": {
            "rows": annotation["rows"],
            "unique_thread_ids": annotation["unique_thread_ids"],
            "labeled_threads": annotation["labeled_threads"],
            "label_coverage": annotation["label_coverage"],
            "excerpt": annotation["excerpt"],
            "agreement": annotation["agreement"],
            "structural_issues": annotation["structural_issues"],
            "cross_field_mismatches": annotation["cross_field_mismatches"],
        },
        "ml_readiness": ml["readiness"],
        "clean": clean["versions"],
    }
    io_utils.write_json(_native(payload), config.REPORTS / "audit_summary.json")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Arabic ClaimGraph data audit")
    parser.add_argument("--skip-raw-copy", action="store_true",
                        help="Do not refresh the verified copies under data/raw/")
    args = parser.parse_args(argv)

    config.ensure_directories()
    logger = io_utils.setup_logging(config.REPORTS / "audit.log")
    logger.info("=" * 72)
    logger.info("Arabic ClaimGraph data audit starting")
    logger.info("Repository: %s", config.ROOT)
    logger.info("Seed: %s", config.SEED)

    raw_manifest = {}
    try:
        if not args.skip_raw_copy:
            raw_manifest = io_utils.copy_raw_sources(logger)
            io_utils.write_json(_native(raw_manifest), config.RAW / "manifest.json")
            logger.info("Raw copies verified: %d files", len(raw_manifest["files"]))

        data = inventory.load_all_sources(logger)

        logger.info("Stage 1/7: inventory")
        inv = inventory.build_inventory(data, logger)

        logger.info("Stage 2/7: data quality")
        quality = quality_audit.audit_quality(data, logger)

        logger.info("Stage 3/7: thread tree validation")
        tree = tree_validation.validate_trees(data, logger)

        logger.info("Stage 4/7: annotation validation")
        annotation = annotation_validation.validate_annotation(data, logger)

        logger.info("Stage 5/7: ML readiness and splits")
        ml = ml_readiness.build_ml_readiness(
            data, annotation, quality["cross_version"]["relationships"], logger)

        logger.info("Stage 6/7: processed and clean datasets")
        processed = cleaning.build_processed(data, tree, quality, logger)
        clean = cleaning.build_clean(data, processed, quality, logger)
        cleaning.write_quarantine_readme(quality, clean)

        _write_splits(ml, data, logger)

        logger.info("Stage 7/7: statistics and reports")
        stats = statistics_report.generate_statistics(
            data, processed, inv, quality, tree, annotation, ml, logger)

        # Combined reproducibility manifest.
        manifests = {
            "run": _native({
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "python": platform.python_version(),
                "seed": config.SEED,
            }),
            "raw": _native(raw_manifest),
            "processed": _native(processed["manifest"]),
            "clean": _native(clean["manifest"]),
        }
        io_utils.write_json(manifests, config.PROCESSED / "manifest.json")
        _write_summary(inv, quality, tree, annotation, ml, clean)

        report_writer.write_all_reports(inv, quality, tree, annotation, ml,
                                        clean, stats, logger)

        logger.info("Audit complete")
        logger.info("Quality: %s", quality["summary"])
        logger.info("ML readiness: corpus=%s, supervised=%s",
                    ml["readiness"]["corpus_integrity"],
                    ml["readiness"]["supervised_ml"])
        print("\nAudit complete. Open reports/final_report.md for the summary.")
        return 0
    except Exception:
        logger.exception("Audit failed")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
