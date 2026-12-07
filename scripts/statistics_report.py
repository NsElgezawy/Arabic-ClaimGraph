"""Statistics and figures for the audit reports."""
from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Dict

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from . import config
from .io_utils import write_json, write_csv


def _year(threads: pd.DataFrame) -> pd.Series:
    if "year" in threads.columns:
        return pd.to_numeric(threads["year"], errors="coerce")
    return pd.to_datetime(threads["created_utc_iso"], errors="coerce", utc=True).dt.year


def _save(fig, name: str) -> str:
    path = config.FIGURES / name
    fig.tight_layout()
    fig.savefig(path, dpi=130)
    plt.close(fig)
    return str(path)


def generate_statistics(data: Dict[str, Any], processed: Dict[str, Any],
                        inventory: Dict[str, Any],
                        quality: Dict[str, Any], tree: Dict[str, Any],
                        annotation: Dict[str, Any], ml: Dict[str, Any],
                        logger: logging.Logger) -> Dict[str, Any]:
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    stats: Dict[str, Any] = {}
    figures = []

    # --- per year threads/comments ---
    year_table = {}
    for version in ("V1", "V2"):
        threads = data[version]["threads"]
        comments = data[version]["comments"]
        yr_t = _year(threads).value_counts().sort_index()
        cy = pd.to_datetime(pd.to_numeric(comments["created_utc"], errors="coerce"),
                            unit="s", utc=True, errors="coerce").dt.year
        yr_c = cy.value_counts().sort_index()
        year_table[version] = {
            "threads": {str(int(k)): int(v) for k, v in yr_t.items()},
            "comments": {str(int(k)): int(v) for k, v in yr_c.items()},
        }
    stats["per_year"] = year_table

    fig, axes = plt.subplots(1, 2, figsize=(13, 5))
    for version, ax, metric in (("V1", axes[0], "threads"), ("V2", axes[0], "threads"),
                                ("V1", axes[1], "comments"), ("V2", axes[1], "comments")):
        series = pd.Series(year_table[version][metric], dtype=float).sort_index()
        ax.plot(series.index, series.values, marker="o", label=version)
    axes[0].set_title("Threads per year")
    axes[0].set_xlabel("Year"); axes[0].set_ylabel("Threads")
    axes[1].set_title("Comments per year (by created_utc)")
    axes[1].set_xlabel("Year"); axes[1].set_ylabel("Comments")
    for ax in axes:
        ax.legend(); ax.grid(alpha=0.3)
    figures.append(_save(fig, "threads_comments_by_year.png"))

    # --- per subreddit ---
    sub_table = {}
    for version in ("V1", "V2"):
        sub_table[version] = {str(k): int(v) for k, v in
                              data[version]["threads"]["subreddit"].value_counts().items()}
    stats["per_subreddit"] = sub_table
    sub_df = pd.DataFrame(sub_table).fillna(0).sort_values("V2")
    fig, ax = plt.subplots(figsize=(10, 8))
    sub_df.plot(kind="barh", ax=ax)
    ax.set_title("Threads per subreddit")
    ax.set_xlabel("Threads")
    fig.tight_layout()
    figures.append(_save(fig, "threads_by_subreddit.png"))

    # --- comments per thread ---
    cpt = {}
    fig, ax = plt.subplots(figsize=(10, 5))
    for version in ("V1", "V2"):
        counts = data[version]["comments"].groupby("thread_id").size()
        cpt[version] = {
            "min": int(counts.min()), "max": int(counts.max()),
            "mean": round(float(counts.mean()), 2),
            "median": float(counts.median()),
            "p90": float(counts.quantile(0.9)),
        }
        ax.hist(counts.values, bins=50, alpha=0.5, label=version)
    stats["comments_per_thread"] = cpt
    ax.set_title("Comments per thread")
    ax.set_xlabel("Comments"); ax.set_ylabel("Threads")
    ax.legend(); ax.grid(alpha=0.3)
    figures.append(_save(fig, "comments_per_thread.png"))

    # --- depth distribution ---
    depth_table = {v: tree[v]["depth_distribution"] for v in ("V1", "V2")}
    stats["depth_distribution"] = depth_table
    fig, ax = plt.subplots(figsize=(11, 5))
    for version in ("V1", "V2"):
        s = pd.Series({int(k): int(v) for k, v in depth_table[version].items()}).sort_index()
        ax.plot(s.index, s.values, marker=".", label=version)
    ax.set_yscale("log")
    ax.set_title("Comments per tree depth (log scale)")
    ax.set_xlabel("Depth"); ax.set_ylabel("Comments")
    ax.legend(); ax.grid(alpha=0.3)
    figures.append(_save(fig, "depth_distribution.png"))

    # --- language / script distribution ---
    lang_table = {}
    for version in ("V1", "V2"):
        comments = processed[version]["comments"]
        lang_table[version] = {
            "stored_script": {str(k): int(v) for k, v in
                              comments["script"].value_counts().items()},
            "recomputed_script": {str(k): int(v) for k, v in
                                  comments["derived_script_calc"].value_counts().items()}
            if "derived_script_calc" in comments.columns else {},
            "recomputed_language": {str(k): int(v) for k, v in
                                    comments["derived_language_calc"].value_counts().items()}
            if "derived_language_calc" in comments.columns else {},
            "arabizi_suspected": int(comments["derived_arabizi_suspected"].sum())
            if "derived_arabizi_suspected" in comments.columns else 0,
            "nonlinguistic": int(comments["derived_is_nonlinguistic"].sum())
            if "derived_is_nonlinguistic" in comments.columns else 0,
        }
    stats["language"] = lang_table
    fig, ax = plt.subplots(figsize=(10, 5))
    lang_df = pd.DataFrame({
        v: pd.Series(lang_table[v]["recomputed_language"], dtype=float)
        for v in ("V1", "V2")
    }).fillna(0)
    lang_df.plot(kind="bar", ax=ax)
    ax.set_title("Comment language distribution (recomputed)")
    ax.set_xlabel("Language bucket"); ax.set_ylabel("Comments")
    fig.tight_layout()
    figures.append(_save(fig, "language_distribution.png"))

    # --- missing values and duplicates ---
    def _icount(version, prefix):
        for issue in quality["versions"][version]["issues"]:
            if issue["id"].startswith(prefix):
                return int(issue["count"])
        return 0

    md_table = {}
    labels = ["Missing required values", "Duplicate thread IDs",
              "Duplicate comment IDs", "Missing parent comments",
              "Duplicate body in thread", "Orphan threads"]
    for version in ("V1", "V2"):
        issues = quality["versions"][version]["issues"]
        md_table[version] = [
            _icount(version, "missing_value"),
            sum(int(i["count"]) for i in issues
                if i["id"].startswith("duplicate_ids") and i["id"].endswith("threads")),
            sum(int(i["count"]) for i in issues
                if i["id"].startswith("duplicate_ids") and i["id"].endswith("comments")),
            tree[version]["n_missing_parent"],
            _icount(version, "duplicate_body_in_thread"),
            tree[version]["n_orphan_threads"],
        ]
    stats["missing_and_duplicates"] = dict(zip(labels, [
        {v: md_table[v][i] for v in ("V1", "V2")} for i in range(len(labels))]))
    fig, ax = plt.subplots(figsize=(11, 5))
    x = range(len(labels))
    width = 0.38
    ax.bar([i - width / 2 for i in x], [md_table["V1"][i] for i in x],
           width, label="V1")
    ax.bar([i + width / 2 for i in x], [md_table["V2"][i] for i in x],
           width, label="V2")
    ax.set_xticks(list(x))
    ax.set_xticklabels(labels, rotation=20, ha="right")
    ax.set_ylabel("Count")
    ax.set_title("Missing values and duplicates")
    ax.legend()
    fig.tight_layout()
    figures.append(_save(fig, "missing_duplicates.png"))

    # --- issue severity ---
    sev = quality["summary"]["by_severity"]
    stats["quality_summary"] = quality["summary"]
    fig, ax = plt.subplots(figsize=(7, 4))
    if sev:
        pd.Series(sev).sort_values().plot(kind="barh", ax=ax)
    ax.set_title("Audit issues by severity")
    ax.set_xlabel("Issue records")
    fig.tight_layout()
    figures.append(_save(fig, "issue_severity.png"))

    # --- annotation coverage ---
    cov = annotation["label_coverage"]
    stats["annotation"] = {
        "rows": annotation["rows"],
        "labeled_threads": annotation["labeled_threads"],
        "unit_slots_filled": cov["unit_slots_filled"],
        "type_counts": cov["type_counts"],
        "dialect_counts": cov["dialect_counts"],
        "excerpt_refs": annotation["excerpt"]["refs_total"],
    }
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(["Threads", "Labeled threads", "Unit slots filled"],
           [annotation["rows"], annotation["labeled_threads"], cov["unit_slots_filled"]],
           color=["#4c72b0", "#dd8452", "#55a868"])
    ax.set_title("Annotation coverage")
    ax.set_ylabel("Count")
    for i, v in enumerate([annotation["rows"], annotation["labeled_threads"],
                           cov["unit_slots_filled"]]):
        ax.text(i, v, str(v), ha="center", va="bottom")
    fig.tight_layout()
    figures.append(_save(fig, "annotation_coverage.png"))

    # --- split distribution ---
    split_table = {}
    for version in ("V1", "V2", "annotation"):
        s = ml["splits"][version]["split"].value_counts()
        split_table[version] = {str(k): int(v) for k, v in s.items()}
    stats["splits"] = split_table
    fig, ax = plt.subplots(figsize=(8, 4))
    pd.DataFrame(split_table).fillna(0).T.plot(kind="bar", ax=ax)
    ax.set_title("Thread-level split distribution")
    ax.set_ylabel("Threads")
    fig.tight_layout()
    figures.append(_save(fig, "split_distribution.png"))

    stats["figures"] = figures
    write_json(stats, config.PROCESSED / "statistics.json")
    logger.info("Statistics and %d figures written", len(figures))
    return stats
