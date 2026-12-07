"""Data-quality audit for thread and comment datasets.

Checks missing values, duplicates, types, timestamps, encodings, deleted
markers and CSV-vs-JSONL consistency. Produces issue records and a
quarantine list of hard-invalid rows. Nothing is deleted from the source.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from typing import Any, Dict, List

import pandas as pd

from . import config
from .io_utils import parse_bool_series, to_number

MIN_TS = 1104537600      # 2005-01-01, before Reddit existed
MAX_TS = 1798761600      # 2027-01-01, deterministic upper bound
REPLACEMENT_RE = re.compile("\ufffd")
CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
MOJIBAKE_RE = re.compile(r"Ã.|Ø.|Ù.")


def _issue(issue_id: str, severity: str, area: str, count: int,
           detail: str, examples: List[Any] | None = None) -> Dict[str, Any]:
    return {"id": issue_id, "severity": severity, "area": area, "count": int(count),
            "detail": detail, "examples": (examples or [])[:10]}


def _norm_scalar(value: Any) -> str:
    """Normalise a scalar for CSV/JSONL comparison (None == empty string).

    Numeric strings and numbers are compared in one canonical form so that
    CSV ``"1.0"`` equals JSON ``1.0`` and CSV ``"8"`` equals JSON ``8``.
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    text = str(value).strip()
    if text.lower() in ("true", "false"):
        return text.lower()
    try:
        number = float(text)
    except (TypeError, ValueError):
        return text
    if number.is_integer() and abs(number) < 1e15:
        return str(int(number))
    return repr(number)


def _numeric_issues(df: pd.DataFrame, columns: List[str], record_type: str) -> List[Dict[str, Any]]:
    issues = []
    for col in columns:
        if col not in df.columns:
            continue
        coerced = to_number(df[col])
        invalid = df[col].astype(str).str.strip().ne("") & coerced.isna()
        if invalid.any():
            issues.append(_issue(
                f"invalid_numeric_{record_type}_{col}", "high", "types",
                int(invalid.sum()),
                f"Column '{col}' has non-numeric values.",
                df.loc[invalid, col].tolist()))
    return issues


def _type_validation(df: pd.DataFrame, schema: Dict[str, str], record_type: str) -> List[Dict[str, Any]]:
    issues = []
    for col, typ in schema.items():
        if col not in df.columns or typ == "str":
            continue
        series = df[col].astype(str).str.strip()
        if typ == "int":
            coerced = to_number(df[col])
            bad = series.ne("") & coerced.isna()
        elif typ == "float":
            coerced = to_number(df[col])
            bad = series.ne("") & coerced.isna()
        elif typ == "bool":
            parsed = parse_bool_series(df[col])
            bad = series.ne("") & parsed.isna()
        elif typ == "datetime":
            parsed = pd.to_datetime(df[col], errors="coerce", utc=True)
            bad = series.ne("") & parsed.isna()
        else:
            continue
        if bad.any():
            issues.append(_issue(
                f"invalid_type_{record_type}_{col}", "high", "types",
                int(bad.sum()), f"Column '{col}' expected {typ}.",
                df.loc[bad, col].tolist()))
    return issues


def _missing_issues(df: pd.DataFrame, required: List[str], record_type: str) -> List[Dict[str, Any]]:
    issues = []
    for col in required:
        if col not in df.columns:
            issues.append(_issue(f"missing_column_{record_type}_{col}", "critical",
                                 "schema", 1, f"Required column '{col}' absent."))
            continue
        empty = df[col].astype(str).str.strip().eq("")
        if empty.any():
            issues.append(_issue(f"missing_value_{record_type}_{col}", "high",
                                 "missing", int(empty.sum()),
                                 f"Empty '{col}' values in {record_type}."))
    return issues


def _encoding_issues(df: pd.DataFrame, record_type: str) -> List[Dict[str, Any]]:
    issues = []
    for col in ("body", "title", "selftext"):
        if col not in df.columns:
            continue
        series = df[col].astype(str)
        repl = series.str.contains(REPLACEMENT_RE)
        ctrl = series.str.contains(CONTROL_RE)
        moji = series.str.contains(MOJIBAKE_RE)
        if repl.any():
            issues.append(_issue(f"replacement_char_{record_type}_{col}", "high",
                                 "encoding", int(repl.sum()),
                                 f"U+FFFD replacement characters in '{col}'."))
        if ctrl.any():
            issues.append(_issue(f"control_char_{record_type}_{col}", "medium",
                                 "encoding", int(ctrl.sum()),
                                 f"Control characters in '{col}'."))
        if moji.any():
            issues.append(_issue(f"mojibake_like_{record_type}_{col}", "low",
                                 "encoding", int(moji.sum()),
                                 f"Mojibake-like sequences in '{col}' (may be legitimate Latin text)."))
    return issues


def _deleted_markers(df: pd.DataFrame, record_type: str) -> List[Dict[str, Any]]:
    if "body" not in df.columns:
        return []
    lowered = df["body"].astype(str).str.strip().str.lower()
    deleted = lowered.isin(["[deleted]", "[removed]"])
    if deleted.any():
        return [_issue(f"deleted_bodies_{record_type}", "medium", "deleted",
                       int(deleted.sum()), "Literal [deleted]/[removed] bodies present.")]
    return []


def _duplicate_issues(df: pd.DataFrame, id_col: str, record_type: str,
                      full_cols: List[str] | None = None) -> List[Dict[str, Any]]:
    issues = []
    dup_ids = df.duplicated(subset=[id_col], keep=False)
    if dup_ids.any():
        issues.append(_issue(f"duplicate_ids_{record_type}", "critical", "duplicates",
                             int(dup_ids.sum()),
                             f"Duplicate '{id_col}' values.",
                             df.loc[dup_ids, id_col].tolist()))
    if full_cols:
        full_dup = df.duplicated(subset=full_cols, keep=False)
        if full_dup.any():
            issues.append(_issue(f"duplicate_records_{record_type}", "high", "duplicates",
                                 int(full_dup.sum()), "Fully duplicated rows."))
    return issues


def _compare_thread_csv_jsonl(threads: pd.DataFrame, jsonl_by_id: Dict[str, Any],
                              record_type: str) -> List[Dict[str, Any]]:
    issues = []
    field_map = {
        "subreddit": "subreddit", "title": "title",
        "created_utc_iso": "created_iso", "score": "score",
        "num_comments_reported": "num_comments_reported",
        "num_comments_collected": "num_comments_collected",
        "permalink": "permalink", "thread_script": "thread_script",
        "flair": "flair",
    }
    fields = [(csv_field, json_field) for csv_field, json_field in field_map.items()
              if csv_field in threads.columns]
    mismatches: Counter = Counter()
    for _, row in threads.iterrows():
        obj = jsonl_by_id.get(row["thread_id"])
        if obj is None:
            mismatches["missing_thread_in_jsonl"] += 1
            continue
        for csv_field, json_field in fields:
            if _norm_scalar(obj.get(json_field)) != _norm_scalar(row[csv_field]):
                mismatches[csv_field] += 1
    if mismatches:
        issues.append(_issue(f"csv_jsonl_thread_mismatch_{record_type}", "medium",
                             "consistency", sum(mismatches.values()),
                             "Thread CSV/JSONL field mismatches: " + str(dict(mismatches))))
    return issues


def _compare_comment_csv_jsonl(comments: pd.DataFrame, jsonl_by_id: Dict[str, Any],
                               record_type: str) -> List[Dict[str, Any]]:
    issues = []
    nested: Dict[str, Any] = {}
    for obj in jsonl_by_id.values():
        for c in obj.get("comments", []) or []:
            nested[c.get("id")] = c
    csv_ids = set(comments["comment_id"])
    nested_ids = set(nested)
    if csv_ids != nested_ids:
        issues.append(_issue(f"csv_jsonl_comment_id_mismatch_{record_type}", "high",
                             "consistency", len(csv_ids ^ nested_ids),
                             "Comment IDs differ between CSV and nested JSONL.",
                             sorted(csv_ids ^ nested_ids)))
    field_map = {"id": "comment_id", "parent_id": "parent_id", "thread_id": "thread_id",
                 "body": "body", "score": "score", "created_utc": "created_utc",
                 "depth": "depth", "author_hash": "author_hash", "script": "script",
                 "ar_ratio": "ar_ratio", "words": "words", "len_bucket": "len_bucket"}
    mismatches: Counter = Counter()
    for _, row in comments.iterrows():
        obj = nested.get(row["comment_id"])
        if obj is None:
            continue
        for jk, ck in field_map.items():
            if jk in obj and ck in comments.columns:
                if _norm_scalar(obj[jk]) != _norm_scalar(row[ck]):
                    mismatches[ck] += 1
    if mismatches:
        issues.append(_issue(f"csv_jsonl_comment_mismatch_{record_type}", "high",
                             "consistency", sum(mismatches.values()),
                             "Comment CSV/JSONL field mismatches: " + str(dict(mismatches))))
    return issues


def _year_issues(comments: pd.DataFrame, threads: pd.DataFrame,
                 record_type: str) -> List[Dict[str, Any]]:
    issues = []
    if "year" not in comments.columns:
        return issues
    thread_year = threads.set_index("thread_id")["year"]
    mapped = comments["thread_id"].map(thread_year)
    mismatch_thread = to_number(comments["year"]) != to_number(mapped)
    if mismatch_thread.any():
        issues.append(_issue(f"comment_year_vs_thread_year_{record_type}", "medium",
                             "consistency", int(mismatch_thread.sum()),
                             "Comment 'year' differs from its thread's year."))
    created = pd.to_datetime(to_number(comments["created_utc"]), unit="s",
                             utc=True, errors="coerce")
    mismatch_created = to_number(comments["year"]) != created.dt.year
    if mismatch_created.any():
        issues.append(_issue(f"comment_year_vs_created_year_{record_type}", "medium",
                             "consistency", int(mismatch_created.sum()),
                             "Comment 'year' differs from its created_utc year "
                             "(comments crossing a year boundary)."))
    return issues


def _derived_field_issues(comments: pd.DataFrame, record_type: str) -> List[Dict[str, Any]]:
    from .text_analysis import arabic_ratio, classify_script
    issues = []
    if "script" in comments.columns:
        calc = comments["body"].map(classify_script)
        diff = (calc != comments["script"]).sum()
        if diff:
            issues.append(_issue(f"script_label_mismatch_{record_type}", "low",
                                 "derived_fields", int(diff),
                                 "Recomputed script label differs from stored label "
                                 "(threshold rounding)."))
    if "ar_ratio" in comments.columns:
        calc = comments["body"].map(arabic_ratio)
        diff = (abs(calc - to_number(comments["ar_ratio"])) > 0.01).sum()
        if diff:
            issues.append(_issue(f"ar_ratio_mismatch_{record_type}", "low",
                                 "derived_fields", int(diff),
                                 "Stored ar_ratio differs from recomputed value by > 0.01."))
    if "words" in comments.columns:
        calc = comments["body"].map(lambda s: len(str(s).split()))
        diff = (calc != to_number(comments["words"])).sum()
        if diff:
            issues.append(_issue(f"words_mismatch_{record_type}", "low",
                                 "derived_fields", int(diff),
                                 "Stored word count differs from whitespace token count."))
    return issues


def _timestamp_issues(df: pd.DataFrame, record_type: str) -> List[Dict[str, Any]]:
    issues = []
    if "created_utc" in df.columns:
        ts = to_number(df["created_utc"])
        invalid = ts.notna() & ((ts < MIN_TS) | (ts > MAX_TS))
        if invalid.any():
            issues.append(_issue(f"out_of_range_timestamp_{record_type}", "high",
                                 "timestamps", int(invalid.sum()),
                                 "created_utc outside 2005-2027."))
    if "created_utc_iso" in df.columns:
        parsed = pd.to_datetime(df["created_utc_iso"], errors="coerce", utc=True)
        bad = df["created_utc_iso"].astype(str).str.strip().ne("") & parsed.isna()
        if bad.any():
            issues.append(_issue(f"invalid_iso_timestamp_{record_type}", "high",
                                 "timestamps", int(bad.sum()),
                                 "Unparseable created_utc_iso."))
    return issues


def audit_quality(data: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
    result: Dict[str, Any] = {"versions": {}, "issues": [], "quarantine": {}}

    for version in ("V1", "V2"):
        comments: pd.DataFrame = data[version]["comments"].copy()
        threads: pd.DataFrame = data[version]["threads"].copy()
        jsonl_by_id = data[version]["jsonl_by_id"]
        record_type = f"{version}_comments"
        thread_type = f"{version}_threads"
        issues: List[Dict[str, Any]] = []

        # --- comments ---
        issues += _missing_issues(comments, config.REQUIRED_COMMENT_FIELDS, record_type)
        issues += _type_validation(comments, config.SCHEMAS[f"{version}_comments"], record_type)
        issues += _numeric_issues(comments, config.COMMENT_NUMERIC, record_type)
        issues += _timestamp_issues(comments, record_type)
        issues += _encoding_issues(comments, record_type)
        issues += _deleted_markers(comments, record_type)
        issues += _duplicate_issues(comments, "comment_id", record_type,
                                    list(comments.columns))
        issues += _year_issues(comments, threads, record_type)
        issues += _derived_field_issues(comments, record_type)
        issues += _compare_comment_csv_jsonl(comments, jsonl_by_id, record_type)

        depth = to_number(comments["depth"])
        negative_depth = depth < 0
        if negative_depth.any():
            issues.append(_issue(f"negative_depth_{record_type}", "high", "types",
                                 int(negative_depth.sum()), "Negative comment depth."))

        unknown_thread = ~comments["thread_id"].isin(set(threads["thread_id"]))
        if unknown_thread.any():
            issues.append(_issue(f"unknown_thread_ref_{record_type}", "critical",
                                 "references", int(unknown_thread.sum()),
                                 "Comments reference a thread not in the thread table.",
                                 comments.loc[unknown_thread, "comment_id"].tolist()))

        # collected count vs actual
        actual = comments.groupby("thread_id").size()
        reported = to_number(threads.set_index("thread_id")["num_comments_collected"])
        reported = reported.reindex(actual.index).fillna(0)
        count_mismatch = int((actual != reported).sum())
        if count_mismatch:
            issues.append(_issue(f"collected_count_mismatch_{record_type}", "medium",
                                 "consistency", count_mismatch,
                                 "num_comments_collected != actual comment rows."))

        # duplicate body within thread (informational, not duplicate IDs)
        dup_body = int(comments.duplicated(subset=["thread_id", "body"]).sum())
        if dup_body:
            issues.append(_issue(f"duplicate_body_in_thread_{record_type}", "info",
                                 "duplicates", dup_body,
                                 "Repeated comment text within the same thread "
                                 "(distinct comment IDs; often short replies)."))

        # low / negative scores retained
        neg_score = int((to_number(comments["score"]) < 0).sum())
        if neg_score:
            issues.append(_issue(f"negative_score_retained_{record_type}", "info",
                                 "scores", neg_score,
                                 "Negative-score comments retained by design."))

        # --- threads ---
        issues += _missing_issues(threads, config.REQUIRED_THREAD_FIELDS, thread_type)
        issues += _type_validation(threads, config.SCHEMAS[f"{version}_threads"], thread_type)
        issues += _numeric_issues(threads, config.THREAD_NUMERIC, thread_type)
        issues += _timestamp_issues(threads, thread_type)
        issues += _encoding_issues(threads, thread_type)
        issues += _duplicate_issues(threads, "thread_id", thread_type, list(threads.columns))
        issues += _compare_thread_csv_jsonl(threads, jsonl_by_id, thread_type)

        zero_comments = set(threads["thread_id"]) - set(comments["thread_id"])
        if zero_comments:
            issues.append(_issue(f"threads_without_comments_{thread_type}", "medium",
                                 "missing", len(zero_comments),
                                 "Threads with no surviving comments.",
                                 sorted(zero_comments)))

        # --- build quarantine candidates (hard-invalid only, vectorised) ---
        thread_id_set = set(threads["thread_id"])
        comment_reasons: Dict[Any, set] = {}

        def _flag_comments(mask: pd.Series, reason: str) -> None:
            for idx in comments.index[mask.fillna(False)]:
                comment_reasons.setdefault(idx, set()).add(reason)

        for col in config.REQUIRED_COMMENT_FIELDS:
            if col in comments.columns:
                _flag_comments(comments[col].astype(str).str.strip().eq(""),
                               f"empty_{col}")
        for col in config.COMMENT_NUMERIC:
            if col in comments.columns:
                nonempty = comments[col].astype(str).str.strip().ne("")
                _flag_comments(nonempty & to_number(comments[col]).isna(),
                               f"non_numeric_{col}")
        if "depth" in comments.columns:
            _flag_comments(to_number(comments["depth"]) < 0, "negative_depth")
        if "created_utc" in comments.columns:
            ts = to_number(comments["created_utc"])
            _flag_comments(ts.notna() & ((ts < MIN_TS) | (ts > MAX_TS)),
                           "timestamp_out_of_range")
        _flag_comments(~comments["thread_id"].isin(thread_id_set),
                       "unknown_thread_reference")
        _flag_comments(comments.duplicated(subset=["comment_id"], keep="first"),
                       "duplicate_comment_id")

        quarantine_rows: List[Dict[str, Any]] = []
        for idx in sorted(comment_reasons):
            row = comments.loc[idx]
            quarantine_rows.append({
                "record_type": "comment", "version": version,
                "id": row.get("comment_id"), "thread_id": row.get("thread_id"),
                "reasons": ";".join(sorted(comment_reasons[idx])),
            })

        thread_reasons: Dict[Any, set] = {}

        def _flag_threads(mask: pd.Series, reason: str) -> None:
            for idx in threads.index[mask.fillna(False)]:
                thread_reasons.setdefault(idx, set()).add(reason)

        for col in config.REQUIRED_THREAD_FIELDS:
            if col in threads.columns:
                _flag_threads(threads[col].astype(str).str.strip().eq(""),
                              f"empty_{col}")
        if "created_utc_iso" in threads.columns:
            iso = pd.to_datetime(threads["created_utc_iso"], errors="coerce", utc=True)
            _flag_threads(threads["created_utc_iso"].astype(str).str.strip().ne("")
                          & iso.isna(), "invalid_created_utc_iso")
        for idx in sorted(thread_reasons):
            row = threads.loc[idx]
            quarantine_rows.append({
                "record_type": "thread", "version": version,
                "id": row.get("thread_id"), "thread_id": row.get("thread_id"),
                "reasons": ";".join(sorted(thread_reasons[idx])),
            })

        quarantine = pd.DataFrame(quarantine_rows,
                                  columns=["record_type", "version", "id",
                                           "thread_id", "reasons"])
        result["quarantine"][version] = quarantine
        result["versions"][version] = {
            "issues": issues,
            "n_issues": len(issues),
            "n_quarantine": len(quarantine),
            "quarantine_reasons": (quarantine["reasons"].value_counts().to_dict()
                                   if len(quarantine) else {}),
        }
        result["issues"].extend(issues)
        logger.info("%s: %d quality issues, %d quarantine candidates",
                    version, len(issues), len(quarantine))

    # --- cross-version consistency ---
    from .inventory import version_relationships
    rel = version_relationships(data)
    cross_issues = []
    if rel["shared_threads"]:
        cross_issues.append(_issue(
            "cross_version_shared_threads", "high", "leakage",
            rel["shared_threads"],
            "Thread IDs present in both V1 and V2. Merging versions would leak "
            "the same thread across splits; versions are kept separate."))
    if rel["shared_comment_ids"]:
        cross_issues.append(_issue(
            "cross_version_shared_comments", "high", "leakage",
            rel["shared_comment_ids"],
            "Comment IDs present in both V1 and V2."))
    if rel["shared_comment_body_conflicts"]:
        cross_issues.append(_issue(
            "cross_version_body_conflicts", "low", "consistency",
            rel["shared_comment_body_conflicts"],
            "Same comment ID has different body text across versions "
            "(whitespace around redacted mentions).",
            rel["shared_comment_body_conflict_ids"]))
    result["cross_version"] = {"issues": cross_issues, "relationships": rel}
    result["issues"].extend(cross_issues)

    severity = Counter(i["severity"] for i in result["issues"])
    result["summary"] = {
        "total_issues": len(result["issues"]),
        "by_severity": dict(severity),
        "quarantine_total": int(sum(len(q) for q in result["quarantine"].values())),
    }
    logger.info("Quality summary: %s", result["summary"])
    return result
