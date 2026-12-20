"""Tests for dataset loading, validation, deduplication, and leakage prevention."""

from __future__ import annotations

import pandas as pd
import pytest

from spamshield.data import (
    DatasetValidationError,
    load_legacy_csv,
    load_uci_tsv,
    prepare_clean_split,
    validate_dataframe,
)


def test_uci_tsv_loads_cleanly() -> None:
    df = load_uci_tsv()
    assert len(df) > 5500
    assert {"message", "label", "label_name"}.issubset(df.columns)
    assert set(df["label"].unique()) == {0, 1}
    assert df["message"].isna().sum() == 0


def test_legacy_csv_loads_cleanly() -> None:
    df = load_legacy_csv()
    assert len(df) == 5572
    assert set(df["label"].unique()) == {0, 1}


def test_validate_dataframe_rejects_invalid_schema() -> None:
    with pytest.raises(DatasetValidationError, match="Missing required columns"):
        validate_dataframe(pd.DataFrame({"text": ["hello"]}))


def test_validate_dataframe_rejects_invalid_labels() -> None:
    with pytest.raises(DatasetValidationError, match="Invalid label values"):
        validate_dataframe(pd.DataFrame({"message": ["hello"], "label": [2]}))


def test_prepare_clean_split_has_zero_overlap_and_stratification() -> None:
    df = load_uci_tsv()
    train_df, test_df, report = prepare_clean_split(df, test_size=0.20, random_state=42)

    assert report.clean_rows == len(train_df) + len(test_df)
    assert set(train_df["normalized"]).isdisjoint(set(test_df["normalized"]))

    # Stratified class ratio should be tightly preserved
    train_ratio = train_df["label"].mean()
    test_ratio = test_df["label"].mean()
    assert abs(train_ratio - test_ratio) < 0.005


def test_prepare_clean_split_drops_normalized_duplicates_and_conflicts() -> None:
    df = pd.DataFrame(
        {
            "message": [
                "Win £100 now! Visit http://spam.example",
                "Win å£100 now! Visit http://spam.example",  # mojibake duplicate
                "Call me tonight at 5pm",
                "Call me tonight at 5pm",  # exact dup
                "Ok sure",
                "Ok sure",  # conflicting label below
                "Free prize entry text 88888",
                "See you at dinner tomorrow",
                "Exclusive deal for you 99999",
                "Running five minutes late sorry",
                "Claim cash voucher today £500",
                "Did you finish the assignment?",
            ],
            "label": [1, 1, 0, 0, 0, 1, 1, 0, 1, 0, 1, 0],
            "label_name": [
                "spam",
                "spam",
                "ham",
                "ham",
                "ham",
                "spam",
                "spam",
                "ham",
                "spam",
                "ham",
                "spam",
                "ham",
            ],
        }
    )
    train_df, test_df, report = prepare_clean_split(df, test_size=0.25, random_state=42)
    combined_norms = set(train_df["normalized"]) | set(test_df["normalized"])
    assert "ok sure" not in combined_norms
    assert report.conflicting_raw_messages == 1
    assert set(train_df["normalized"]).isdisjoint(set(test_df["normalized"]))
