"""Annotation-sheet validation against the project codebook.

Uses only the categories defined in annotation_guide.pdf. Ambiguous or
missing labels are reported, never auto-resolved or invented.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any, Dict, List

import pandas as pd

from . import config
from .io_utils import parse_bool_series, to_number

EXCERPT_RE = re.compile(r"\[c_([A-Za-z0-9]+)\s+d(\d+)\]")
UNIT_SLOTS = range(1, 7)


def _nonempty(series: pd.Series) -> pd.Series:
    return series.astype(str).str.strip().ne("")


def _collapse_ws(text: str) -> str:
    return re.sub(r"\s+", " ", str(text)).strip()


def validate_annotation(data: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
    ann = data["annotation"].copy()
    v2_threads = data["V2"]["threads"]
    v2_comments = data["V2"]["comments"]

    thread_ids = set(v2_threads["thread_id"])
    comments_by_thread: Dict[str, Dict[str, str]] = {}
    for tid, body, cid in zip(v2_comments["thread_id"], v2_comments["body"],
                              v2_comments["comment_id"]):
        comments_by_thread.setdefault(tid, {})[cid] = body

    structural: List[Dict[str, Any]] = []
    label_issues: List[Dict[str, Any]] = []
    excerpt_issues: List[Dict[str, Any]] = []
    cross_mismatch: Counter = Counter()

    # --- identity / coverage ---
    dup_threads = int(ann["thread_id"].duplicated().sum())
    if dup_threads:
        structural.append({"id": "duplicate_thread_ids", "count": dup_threads,
                           "detail": "Duplicate thread_id rows in annotation sheet."})
    unknown = ann[~ann["thread_id"].isin(thread_ids)]
    if len(unknown):
        structural.append({"id": "unknown_thread_ids", "count": len(unknown),
                           "detail": "Annotation rows whose thread is absent from V2."})

    # --- cross-field consistency with V2 thread table ---
    v2_idx = v2_threads.set_index("thread_id")
    ann_idx = ann.set_index("thread_id")
    common = ann_idx.index.intersection(v2_idx.index)
    pairs = {
        "year": ("year", "year"),
        "n_comments": ("n_comments", "num_comments_collected"),
        "max_depth": ("max_depth", "max_depth"),
        "cue_egy": ("cue_egy", "cue_egy"),
        "cue_lev": ("cue_lev", "cue_lev"),
        "cue_glf": ("cue_glf", "cue_glf"),
        "cue_mag": ("cue_mag", "cue_mag"),
        "cue_msa": ("cue_msa", "cue_msa"),
    }
    for acol, tcol in pairs.values():
        a = ann_idx.loc[common, acol].astype(str).str.strip()
        b = v2_idx.loc[common, tcol].astype(str).str.strip()
        diff = int((a != b).sum())
        if diff:
            cross_mismatch[f"{acol}_vs_{tcol}"] = diff
    title_diff = int((ann_idx.loc[common, "title"].astype(str) !=
                      v2_idx.loc[common, "title"].astype(str)).sum())
    if title_diff:
        cross_mismatch["title"] = title_diff
    # code_switching stored as 0/1 in the sheet but bool in the corpus.
    cs_ann = parse_bool_series(ann_idx.loc[common, "code_switching"])
    cs_v2 = parse_bool_series(v2_idx.loc[common, "code_switching"])
    cs_diff = int((cs_ann != cs_v2).sum())
    if cs_diff:
        cross_mismatch["code_switching_encoding"] = cs_diff

    # --- excerpt references ---
    refs_total = 0
    refs_missing = 0
    refs_wrong_thread = 0
    refs_depth_mismatch = 0
    refs_maxdepth_diff = 0
    excerpt_by_thread: Dict[str, List[str]] = {}
    for _, row in ann.iterrows():
        tid = row["thread_id"]
        refs = EXCERPT_RE.findall(str(row.get("comments_excerpt", "")))
        excerpt_by_thread[tid] = [c for c, _ in refs]
        refs_total += len(refs)
        thread_map = comments_by_thread.get(tid, {})
        depths = []
        for cid, d in refs:
            depths.append(int(d))
            if cid not in thread_map:
                refs_missing += 1
                continue
            actual = v2_comments.loc[v2_comments["comment_id"] == cid, "depth"]
            if len(actual) and int(to_number(actual).iloc[0]) != int(d):
                refs_depth_mismatch += 1
        if depths and "max_depth" in row and str(row["max_depth"]).strip():
            if max(depths) != int(to_number(pd.Series([row["max_depth"]])).iloc[0]):
                refs_maxdepth_diff += 1
    if refs_missing:
        excerpt_issues.append({"id": "excerpt_missing_comment", "count": refs_missing,
                               "detail": "Excerpt comment ids absent from V2 comments."})
    if refs_depth_mismatch:
        excerpt_issues.append({"id": "excerpt_depth_mismatch", "count": refs_depth_mismatch,
                               "detail": "Excerpt depth label != stored comment depth."})
    if refs_maxdepth_diff:
        excerpt_issues.append({"id": "excerpt_maxdepth_differs", "count": refs_maxdepth_diff,
                               "detail": "Max depth in excerpt differs from full-thread "
                                         "max_depth (excerpt is top-12 only; informational)."})

    # --- unit-slot label validation (vacuous while labels are empty) ---
    coverage = Counter()
    type_counter: Counter = Counter()
    stance_counter: Counter = Counter()
    irony_counter: Counter = Counter()
    dialect_counter: Counter = Counter()
    labeled_threads = 0
    total_label_cells = 0

    for _, row in ann.iterrows():
        tid = row["thread_id"]
        thread_map = comments_by_thread.get(tid, {})
        row_labeled = False
        unit_comment_ids: List[str] = []
        for i in UNIT_SLOTS:
            cid = str(row.get(f"u{i}_comment_id", "")).strip()
            span = str(row.get(f"u{i}_span", "")).strip()
            utype = str(row.get(f"u{i}_type", "")).strip()
            irony = str(row.get(f"u{i}_irony", "")).strip()
            stance = str(row.get(f"u{i}_stance", "")).strip()
            canonical = str(row.get(f"u{i}_canonical_ar", "")).strip()
            gloss = str(row.get(f"u{i}_gloss_en", "")).strip()
            slot_has_any = any([cid, span, utype, irony, stance, canonical, gloss])
            if not slot_has_any:
                continue
            row_labeled = True
            total_label_cells += 1
            coverage[f"u{i}"] += 1
            if not cid:
                label_issues.append({"id": f"u{i}_missing_comment_id", "thread": tid,
                                     "detail": "Unit has labels but no comment_id."})
            elif cid not in thread_map:
                label_issues.append({"id": f"u{i}_unknown_comment_id", "thread": tid,
                                     "comment_id": cid,
                                     "detail": "Unit comment_id not in this thread."})
            else:
                unit_comment_ids.append(cid)
                if span:
                    body = thread_map[cid]
                    if span not in body and _collapse_ws(span) not in _collapse_ws(body):
                        label_issues.append({"id": f"u{i}_span_not_verbatim",
                                             "thread": tid, "comment_id": cid,
                                             "detail": "Span is not a verbatim substring."})
            if utype:
                type_counter[utype] += 1
                if utype not in config.UNIT_TYPES:
                    label_issues.append({"id": f"u{i}_invalid_type", "thread": tid,
                                         "value": utype,
                                         "detail": f"Type not in {config.UNIT_TYPES}."})
            else:
                label_issues.append({"id": f"u{i}_missing_type", "thread": tid,
                                     "detail": "Unit has labels but no type."})
            if irony:
                irony_counter[irony] += 1
                if irony not in ("0", "1"):
                    label_issues.append({"id": f"u{i}_invalid_irony", "thread": tid,
                                         "value": irony, "detail": "Irony must be 0 or 1."})
            if stance:
                stance_counter[stance] += 1
                if stance not in config.STANCES:
                    label_issues.append({"id": f"u{i}_invalid_stance", "thread": tid,
                                         "value": stance,
                                         "detail": f"Stance not in {config.STANCES}."})
        if len(unit_comment_ids) != len(set(unit_comment_ids)):
            label_issues.append({"id": "repeated_unit_comment", "thread": tid,
                                 "detail": "Same comment used for multiple units "
                                           "(allowed, flagged for review)."})
        key_points = [str(row.get(f"key_point_{i}", "")).strip()
                      for i in range(1, 8)]
        n_key = sum(1 for k in key_points if k)
        if row_labeled and (n_key < 3 or n_key > 7):
            label_issues.append({"id": "key_point_count", "thread": tid,
                                 "value": n_key,
                                 "detail": "Guide expects 3-7 key points."})
        dialect = str(row.get("thread_dialect", "")).strip()
        if dialect:
            dialect_counter[dialect] += 1
            if dialect not in config.DIALECTS:
                label_issues.append({"id": "invalid_thread_dialect", "thread": tid,
                                     "value": dialect,
                                     "detail": f"Dialect not in {config.DIALECTS}."})
        if row_labeled:
            labeled_threads += 1
            if not str(row.get("annotator_id", "")).strip():
                label_issues.append({"id": "missing_annotator_id", "thread": tid,
                                     "detail": "Labels present but annotator_id empty."})
            mins = str(row.get("minutes_spent", "")).strip()
            if mins and pd.isna(to_number(pd.Series([mins])).iloc[0]):
                label_issues.append({"id": "invalid_minutes_spent", "thread": tid,
                                     "value": mins, "detail": "minutes_spent not numeric."})

    agreement = {
        "computable": False,
        "reason": "No labels are present in the single annotation sheet. The guide "
                  "requires two independent annotator copies to compute "
                  "Krippendorff's alpha; only one empty template exists.",
    }

    result = {
        "rows": int(len(ann)),
        "unique_thread_ids": int(ann["thread_id"].nunique()),
        "threads_in_v2": int(ann["thread_id"].isin(thread_ids).sum()),
        "duplicate_thread_ids": dup_threads,
        "labeled_threads": labeled_threads,
        "label_coverage": {
            "labeled_threads": labeled_threads,
            "total_threads": int(len(ann)),
            "unit_slots_filled": int(total_label_cells),
            "unit_slots_per_thread_max": 6,
            "unit_slot_fill": dict(coverage),
            "type_counts": dict(type_counter),
            "stance_counts": dict(stance_counter),
            "irony_counts": dict(irony_counter),
            "dialect_counts": dict(dialect_counter),
            "key_point_nonempty": int(sum(
                (ann[f"key_point_{i}"].astype(str).str.strip() != "").sum()
                for i in range(1, 8))),
            "annotator_id_nonempty": int(
                (ann["annotator_id"].astype(str).str.strip() != "").sum()),
            "minutes_spent_nonempty": int(
                (ann["minutes_spent"].astype(str).str.strip() != "").sum()),
        },
        "structural_issues": structural,
        "label_issues": label_issues,
        "excerpt": {
            "refs_total": refs_total,
            "refs_missing": refs_missing,
            "refs_wrong_thread": refs_wrong_thread,
            "refs_depth_mismatch": refs_depth_mismatch,
            "refs_maxdepth_differs": refs_maxdepth_diff,
            "issues": excerpt_issues,
        },
        "cross_field_mismatches": dict(cross_mismatch),
        "agreement": agreement,
        "categories": {
            "unit_types": config.UNIT_TYPES,
            "stances": config.STANCES,
            "dialects": config.DIALECTS,
            "irony_values": config.IRONY_VALUES,
        },
    }
    logger.info(
        "Annotation: %d rows, %d unique threads, %d labeled threads, %d label issues, "
        "%d excerpt refs (%d missing)",
        result["rows"], result["unique_thread_ids"], labeled_threads,
        len(label_issues), refs_total, refs_missing)
    return result


def normalize_annotation(ann: pd.DataFrame) -> pd.DataFrame:
    """Return a normalised *copy* of the annotation sheet for downstream use.

    Converts code_switching to a real boolean and adds parsed unit helpers.
    Original text and labels are untouched.
    """
    out = ann.copy()
    if "code_switching" in out.columns:
        out["code_switching_bool"] = parse_bool_series(out["code_switching"])
    for i in UNIT_SLOTS:
        cid = f"u{i}_comment_id"
        if cid in out.columns:
            out[f"u{i}_filled"] = out[cid].astype(str).str.strip().ne("")
    return out
