"""Dataset validation, deduplication, and leak-free stratified splitting."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any

import pandas as pd
from sklearn.model_selection import train_test_split

from spamshield.config import LABEL_HAM, LABEL_SPAM, RANDOM_SEED, TEST_SIZE
from spamshield.preprocessing import normalize_text


class DatasetValidationError(ValueError):
    """Raised when a dataset fails structural or label integrity checks."""


@dataclass(frozen=True)
class DatasetValidationReport:
    """Structured summary of dataset quality and class balance checks."""

    raw_rows: int
    null_rows: int
    empty_rows: int
    exact_duplicate_rows: int
    normalized_duplicate_rows: int
    conflicting_raw_messages: int
    conflicting_normalized_messages: int
    clean_rows: int
    ham_count: int
    spam_count: int
    spam_ratio: float
    imbalance_ratio_ham_to_spam: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_dataframe(df: pd.DataFrame) -> DatasetValidationReport:
    """Validate required columns, label values, nulls, duplicates, and conflicts."""
    required_cols = {"message", "label"}
    missing = required_cols - set(df.columns)
    if missing:
        raise DatasetValidationError(f"Missing required columns: {sorted(missing)}")
    if len(df) == 0:
        raise DatasetValidationError("Dataset is empty.")

    unique_labels = set(df["label"].dropna().unique().tolist())
    if not unique_labels.issubset({LABEL_HAM, LABEL_SPAM}):
        raise DatasetValidationError(f"Invalid label values found: {sorted(unique_labels)}")
    if df["label"].isna().any():
        raise DatasetValidationError("Dataset contains null labels.")

    raw_rows = len(df)
    null_rows = int(df["message"].isna().sum())
    non_null = df.dropna(subset=["message"]).copy()
    non_null["message"] = non_null["message"].astype(str)
    empty_rows = int((non_null["message"].str.strip() == "").sum())
    non_empty = non_null[non_null["message"].str.strip() != ""].copy()

    # Exact duplicate counts
    exact_dup_rows = int(non_empty.duplicated(subset=["message", "label"]).sum())
    raw_label_sets = non_empty.groupby("message")["label"].nunique()
    conflicting_raw = int((raw_label_sets > 1).sum())

    # Deduplicate raw exact pairs first, then inspect normalized collisions
    dedup_raw = non_empty.drop_duplicates(subset=["message", "label"]).copy()
    dedup_raw["normalized"] = [normalize_text(m) for m in dedup_raw["message"]]
    dedup_raw = dedup_raw[dedup_raw["normalized"].str.len() > 0].copy()

    norm_label_sets = dedup_raw.groupby("normalized")["label"].nunique()
    conflicting_norm = int((norm_label_sets > 1).sum())
    norm_dup_rows = int(dedup_raw.duplicated(subset=["normalized", "label"]).sum())

    # Final clean set: drop normalized duplicates & any conflicting normalized texts
    conflicting_norms = set(norm_label_sets[norm_label_sets > 1].index)
    clean_df = dedup_raw[~dedup_raw["normalized"].isin(conflicting_norms)].drop_duplicates(
        subset=["normalized"]
    )
    ham_count = int((clean_df["label"] == LABEL_HAM).sum())
    spam_count = int((clean_df["label"] == LABEL_SPAM).sum())
    if ham_count == 0 or spam_count == 0:
        raise DatasetValidationError("Both ham and spam classes must be present after cleaning.")

    return DatasetValidationReport(
        raw_rows=raw_rows,
        null_rows=null_rows,
        empty_rows=empty_rows,
        exact_duplicate_rows=exact_dup_rows,
        normalized_duplicate_rows=norm_dup_rows,
        conflicting_raw_messages=conflicting_raw,
        conflicting_normalized_messages=conflicting_norm,
        clean_rows=len(clean_df),
        ham_count=ham_count,
        spam_count=spam_count,
        spam_ratio=round(spam_count / len(clean_df), 4),
        imbalance_ratio_ham_to_spam=round(ham_count / spam_count, 2),
    )


def prepare_clean_split(
    df: pd.DataFrame,
    *,
    test_size: float = TEST_SIZE,
    random_state: int = RANDOM_SEED,
) -> tuple[pd.DataFrame, pd.DataFrame, DatasetValidationReport]:
    """Deduplicate strictly BEFORE splitting and perform a stratified holdout split.

    Guarantees zero exact or normalized-text overlap between train and test sets.
    """
    report = validate_dataframe(df)

    clean = df.dropna(subset=["message"]).copy()
    clean["message"] = clean["message"].astype(str)
    clean = clean[clean["message"].str.strip() != ""].copy()
    clean = clean.drop_duplicates(subset=["message", "label"]).copy()
    clean["normalized"] = [normalize_text(m) for m in clean["message"]]
    clean = clean[clean["normalized"].str.len() > 0].copy()

    # Drop any normalized texts with conflicting labels defensively
    norm_label_counts = clean.groupby("normalized")["label"].nunique()
    conflicting_norms = set(norm_label_counts[norm_label_counts > 1].index)
    clean = clean[~clean["normalized"].isin(conflicting_norms)]

    # Keep first deterministic occurrence per normalized message to stop near-exact leakage
    clean = clean.drop_duplicates(subset=["normalized"], keep="first").reset_index(drop=True)

    train_df, test_df = train_test_split(
        clean[["message", "label", "label_name", "normalized"]],
        test_size=test_size,
        random_state=random_state,
        stratify=clean["label"],
    )
    train_df = train_df.reset_index(drop=True)
    test_df = test_df.reset_index(drop=True)

    # Hard leakage assertion
    overlap = set(train_df["normalized"]).intersection(set(test_df["normalized"]))
    if overlap:
        raise DatasetValidationError(
            f"Train/test leakage detected: {len(overlap)} overlapping normalized messages."
        )

    return train_df, test_df, report
