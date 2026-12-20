"""Robust dataset loaders for the clean UCI TSV and preserved legacy CSV."""

from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd

from spamshield.config import LABEL_HAM, LABEL_SPAM, LEGACY_CSV_PATH, UCI_DATASET_PATH

_LABEL_MAP = {"ham": LABEL_HAM, "spam": LABEL_SPAM}


def load_uci_tsv(path: Path = UCI_DATASET_PATH) -> pd.DataFrame:
    """Load the official UTF-8 tab-separated UCI SMS Spam Collection file."""
    if not path.exists():
        raise FileNotFoundError(f"UCI dataset not found: {path}")

    rows: list[tuple[str, str]] = []
    with path.open("r", encoding="utf-8", errors="strict") as fh:
        for line_no, raw_line in enumerate(fh, start=1):
            line = raw_line.rstrip("\r\n")
            if not line:
                continue
            parts = line.split("\t", maxsplit=1)
            if len(parts) != 2:
                raise ValueError(
                    f"Malformed TSV row at line {line_no} in {path}: {raw_line[:80]!r}"
                )
            label_str, message = parts[0].strip().lower(), parts[1]
            if label_str not in _LABEL_MAP:
                raise ValueError(f"Unexpected label {label_str!r} at line {line_no} in {path}")
            rows.append((label_str, message))

    df = pd.DataFrame(rows, columns=["label_name", "message"])
    df["label"] = df["label_name"].map(_LABEL_MAP).astype("int64")
    return df[["message", "label", "label_name"]]


def load_legacy_csv(path: Path = LEGACY_CSV_PATH) -> pd.DataFrame:
    """Load the preserved Kaggle Latin-1 spam.csv (reconstructing truncated cols warning-free)."""
    if not path.exists():
        raise FileNotFoundError(f"Legacy CSV dataset not found: {path}")

    rows: list[tuple[str, str]] = []
    with path.open("r", encoding="latin1", newline="") as fh:
        reader = csv.reader(fh)
        header = next(reader, None)
        if header is None or len(header) < 2 or header[0] != "v1" or header[1] != "v2":
            raise ValueError(f"Unexpected CSV header in {path}: {header!r}")
        for line_no, record in enumerate(reader, start=2):
            if len(record) < 2:
                continue
            label_str = record[0].strip().lower()
            if label_str not in _LABEL_MAP:
                raise ValueError(f"Unexpected label {label_str!r} at line {line_no} in {path}")
            # Strictly replicate v1 column selection (v2 only) when inspecting legacy baseline
            rows.append((label_str, record[1]))

    df = pd.DataFrame(rows, columns=["label_name", "message"])
    df["label"] = df["label_name"].map(_LABEL_MAP).astype("int64")
    return df[["message", "label", "label_name"]]


def load_dataset(source: str = "uci") -> tuple[pd.DataFrame, Path]:
    """Load dataset by logical source name ('uci' or 'legacy_csv')."""
    if source == "uci":
        return load_uci_tsv(UCI_DATASET_PATH), UCI_DATASET_PATH
    if source == "legacy_csv":
        return load_legacy_csv(LEGACY_CSV_PATH), LEGACY_CSV_PATH
    raise ValueError(f"Unknown dataset source {source!r}; expected 'uci' or 'legacy_csv'.")
