"""Reddit thread-tree validation.

Preserves every original ID and relationship. Missing parents are treated
as upstream deletions and reported, never repaired or invented.
"""
from __future__ import annotations

import logging
from collections import deque
from typing import Any, Dict, List

import pandas as pd


def _walk_depth(comment_id: str, parents: Dict[str, str],
                memo: Dict[str, int], visiting: set) -> int | None:
    """Depth by walking parent_id up; None if a parent is missing/cyclic."""
    if comment_id in memo:
        return memo[comment_id]
    if comment_id in visiting:
        return None
    parent = parents.get(comment_id)
    if parent is None:
        return None
    if parent.startswith("t3_"):
        memo[comment_id] = 0  # top-level comment
        return 0
    if not parent.startswith("t1_"):
        return None
    pid = parent[3:]
    if pid not in parents:
        return None
    visiting.add(comment_id)
    parent_depth = _walk_depth(pid, parents, memo, visiting)
    visiting.discard(comment_id)
    if parent_depth is None:
        return None
    memo[comment_id] = parent_depth + 1
    return memo[comment_id]


def validate_version_tree(comments: pd.DataFrame, threads: pd.DataFrame,
                          version: str) -> Dict[str, Any]:
    parent = dict(zip(comments["comment_id"], comments["parent_id"]))
    depth = dict(zip(comments["comment_id"],
                     pd.to_numeric(comments["depth"], errors="coerce")))
    thread_of = dict(zip(comments["comment_id"], comments["thread_id"]))
    thread_ids = set(threads["thread_id"])

    missing_parent: List[Dict[str, Any]] = []
    wrong_thread_ref: List[Dict[str, Any]] = []
    invalid_prefix: List[Dict[str, Any]] = []
    self_parent: List[str] = []
    depth_mismatch: List[Dict[str, Any]] = []
    depth_unverifiable: List[str] = []

    for cid, pid in parent.items():
        tid = thread_of.get(cid)
        if pid == cid or pid == f"t1_{cid}":
            self_parent.append(cid)
            continue
        if pid.startswith("t3_"):
            if pid[3:] != tid:
                wrong_thread_ref.append({"comment_id": cid, "thread_id": tid,
                                         "parent_id": pid})
        elif pid.startswith("t1_"):
            if pid[3:] not in parent:
                missing_parent.append({"comment_id": cid, "thread_id": tid,
                                       "parent_id": pid,
                                       "depth": int(depth[cid]) if pd.notna(depth[cid]) else None})
        else:
            invalid_prefix.append({"comment_id": cid, "thread_id": tid,
                                   "parent_id": pid})

    # Depth verification for comments whose full parent chain survives.
    memo: Dict[str, int] = {}
    for cid in parent:
        walked = _walk_depth(cid, parent, memo, set())
        if walked is None:
            depth_unverifiable.append(cid)
        else:
            stored = depth.get(cid)
            if pd.notna(stored) and int(stored) != walked:
                depth_mismatch.append({"comment_id": cid, "thread_id": thread_of[cid],
                                       "stored_depth": int(stored),
                                       "computed_depth": walked})

    # Cycle detection via iterative parent walk (colors: 1 visiting, 2 done).
    cycles: List[List[str]] = []
    state: Dict[str, int] = {}
    for start in parent:
        if state.get(start, 0) == 2:
            continue
        path: List[str] = []
        position: Dict[str, int] = {}
        cur = start
        while True:
            if state.get(cur, 0) == 2:
                break
            if cur in position:
                cycles.append(path[position[cur]:])
                break
            if cur not in parent:
                break
            position[cur] = len(path)
            path.append(cur)
            state[cur] = 1
            pid = parent[cur]
            if not pid.startswith("t1_"):
                break  # reached the thread root: not a cycle
            cur = pid[3:]
        for node in path:
            state[node] = 2

    # Reachability from roots (parent == t3_thread).
    children: Dict[str, List[str]] = {}
    roots_by_thread: Dict[str, List[str]] = {}
    for cid, pid in parent.items():
        if pid.startswith("t3_"):
            roots_by_thread.setdefault(pid[3:], []).append(cid)
        elif pid.startswith("t1_"):
            children.setdefault(pid[3:], []).append(cid)
    reachable = set()
    queue: deque = deque()
    for roots in roots_by_thread.values():
        queue.extend(roots)
    while queue:
        cid = queue.popleft()
        if cid in reachable:
            continue
        reachable.add(cid)
        queue.extend(children.get(cid, []))

    unreachable = sorted(set(parent) - reachable)
    unreachable_threads = sorted({thread_of[c] for c in unreachable})

    # Root/depth consistency.
    depth0 = {cid for cid, d in depth.items() if pd.notna(d) and int(d) == 0}
    roots = {cid for cid, pid in parent.items() if pid.startswith("t3_")}
    root_not_depth0 = sorted(roots - depth0)
    depth0_not_root = sorted(depth0 - roots)

    # Threads with no root at all.
    threads_with_comments = set(comments["thread_id"])
    threads_without_root = sorted(threads_with_comments - set(roots_by_thread))

    orphan_threads = sorted({r["thread_id"] for r in missing_parent})
    depth_series = pd.to_numeric(comments["depth"], errors="coerce")
    return {
        "version": version,
        "n_threads": int(len(thread_ids)),
        "n_threads_with_comments": int(len(threads_with_comments)),
        "n_comments": int(len(comments)),
        "n_roots": int(len(roots)),
        "n_replies": int(len(parent) - len(roots)),
        "n_missing_parent": int(len(missing_parent)),
        "n_orphan_threads": int(len(orphan_threads)),
        "n_wrong_thread_ref": int(len(wrong_thread_ref)),
        "n_invalid_prefix": int(len(invalid_prefix)),
        "n_self_parent": int(len(self_parent)),
        "n_cycles": int(len(cycles)),
        "n_depth_mismatch": int(len(depth_mismatch)),
        "n_depth_unverifiable": int(len(depth_unverifiable)),
        "n_unreachable": int(len(unreachable)),
        "n_unreachable_threads": int(len(unreachable_threads)),
        "n_root_not_depth0": int(len(root_not_depth0)),
        "n_depth0_not_root": int(len(depth0_not_root)),
        "n_threads_without_root": int(len(threads_without_root)),
        "max_depth": int(depth_series.max()) if depth_series.notna().any() else 0,
        "depth_distribution": {int(k): int(v) for k, v in
                               depth_series.value_counts().sort_index().items()},
        "missing_parent": missing_parent,
        "missing_parent_ids": [r["comment_id"] for r in missing_parent],
        "wrong_thread_ref": wrong_thread_ref,
        "wrong_thread_ref_ids": [r["comment_id"] for r in wrong_thread_ref],
        "invalid_prefix": invalid_prefix,
        "self_parent": self_parent,
        "cycles": cycles,
        "depth_mismatch": depth_mismatch,
        "depth_mismatch_ids": [r["comment_id"] for r in depth_mismatch],
        "computed_depths": memo,
        "unreachable": unreachable,
        "unreachable_ids": unreachable,
        "unreachable_threads": unreachable_threads,
        "orphan_thread_ids": orphan_threads,
        "threads_without_root": threads_without_root,
        "root_not_depth0": root_not_depth0,
        "depth0_not_root": depth0_not_root,
    }


def validate_trees(data: Dict[str, Any], logger: logging.Logger) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    orphan_frames = []
    for version in ("V1", "V2"):
        comments = data[version]["comments"]
        threads = data[version]["threads"]
        res = validate_version_tree(comments, threads, version)
        result[version] = res
        if res["missing_parent"]:
            orphan_frames.append(pd.DataFrame(res["missing_parent"]).assign(version=version))
        logger.info(
            "%s tree: %d comments, %d roots, %d missing parents (%d threads), "
            "%d cycles, %d depth mismatches, max depth %d",
            version, res["n_comments"], res["n_roots"], res["n_missing_parent"],
            res["n_orphan_threads"], res["n_cycles"], res["n_depth_mismatch"],
            res["max_depth"])
    result["orphan_records"] = (pd.concat(orphan_frames, ignore_index=True)
                                if orphan_frames else pd.DataFrame(
                                    columns=["comment_id", "thread_id", "parent_id",
                                             "depth", "version"]))
    return result
