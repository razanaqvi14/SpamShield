"""Dataset loading, validation, and leak-free splitting utilities."""

from spamshield.data.loader import load_dataset, load_legacy_csv, load_uci_tsv
from spamshield.data.validator import (
    DatasetValidationError,
    DatasetValidationReport,
    prepare_clean_split,
    validate_dataframe,
)

__all__ = [
    "DatasetValidationError",
    "DatasetValidationReport",
    "load_dataset",
    "load_legacy_csv",
    "load_uci_tsv",
    "prepare_clean_split",
    "validate_dataframe",
]
