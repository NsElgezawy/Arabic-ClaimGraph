"""I/O helpers: logging, hashing, safe reads and reproducible writes."""
from __future__ import annotations

import csv
import hashlib
import json
import logging
import os
import shutil
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, Iterable, List

import pandas as pd

from . import config


def setup_logging(log_path: Path | None = None) -> logging.Logger:
    """Configure a console + file logger. Safe to call more than once."""
    logger = logging.getLogger("claimgraph")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%Y-%m-%d %H:%M:%S")

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(fmt)
    logger.addHandler(stream)

    if log_path is not None:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_path, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    return logger


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_csv(path: Path) -> pd.DataFrame:
    """Read a CSV as all-strings, preserving empty strings (no NaN coercion)."""
    return pd.read_csv(path, encoding="utf-8-sig", dtype=str,
                       keep_default_na=False, na_values=[])


def load_jsonl(path: Path) -> List[Dict[str, Any]]:
    """Read a JSONL file, raising a clear error on a malformed line."""
    records: List[Dict[str, Any]] = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        for lineno, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSONL at {path}:{lineno}: {exc}") from exc
    return records


def _atomic_write(path: Path, writer) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
    os.close(fd)
    try:
        writer(tmp)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


def write_csv(df: pd.DataFrame, path: Path) -> None:
    _atomic_write(path, lambda p: df.to_csv(p, index=False, encoding="utf-8"))


def write_jsonl(records: Iterable[Dict[str, Any]], path: Path) -> None:
    def _write(p: str) -> None:
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            for rec in records:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    _atomic_write(path, _write)


def write_json(obj: Any, path: Path) -> None:
    def _write(p: str) -> None:
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False, indent=2, default=str)
    _atomic_write(path, _write)


def write_text(text: str, path: Path) -> None:
    def _write(p: str) -> None:
        with open(p, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
    _atomic_write(path, _write)


def copy_raw_sources(logger: logging.Logger) -> Dict[str, Any]:
    """Copy original files into data/raw/<version>/ without touching originals.

    Returns a manifest of original + copy paths and SHA-256 hashes.
    """
    manifest: Dict[str, Any] = {"files": []}
    for version, entries in config.SOURCES.items():
        dest_dir = config.RAW / version
        dest_dir.mkdir(parents=True, exist_ok=True)
        for key, src in entries.items():
            if not src.exists():
                logger.warning("Source missing, cannot copy: %s", src)
                continue
            dest = dest_dir / config.RAW_COPIES[version][key]
            shutil.copy2(src, dest)
            manifest["files"].append({
                "version": version,
                "key": key,
                "original": str(src),
                "copy": str(dest),
                "original_sha256": sha256_file(src),
                "copy_sha256": sha256_file(dest),
                "bytes": src.stat().st_size,
                "verified": sha256_file(src) == sha256_file(dest),
            })
    return manifest


def to_number(series: pd.Series) -> pd.Series:
    """Coerce a string series to numeric, preserving NaN for invalid values."""
    return pd.to_numeric(series, errors="coerce")


def parse_bool_series(series: pd.Series) -> pd.Series:
    """Normalise a variety of boolean encodings to real booleans."""
    def _one(v: Any) -> Any:
        if isinstance(v, bool):
            return v
        s = str(v).strip().lower()
        if s in ("true", "1", "yes", "y"):
            return True
        if s in ("false", "0", "no", "n"):
            return False
        return None
    return series.map(_one)


def safe_div(numerator: float, denominator: float) -> float:
    return float(numerator) / float(denominator) if denominator else 0.0


def relpath(path: Path) -> str:
    """Repository-relative POSIX path for reports."""
    try:
        return Path(path).resolve().relative_to(config.ROOT).as_posix()
    except Exception:
        return str(path)
