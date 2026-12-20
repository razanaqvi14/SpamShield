"""Centralized configuration, paths, and constants for SpamShield."""

from __future__ import annotations

import os
from dataclasses import asdict, dataclass
from pathlib import Path

MODEL_VERSION = "2.0.0"
RANDOM_SEED = 42
TEST_SIZE = 0.20
CV_FOLDS = 5

# Input hygiene limits
MAX_INPUT_CHARS = 5000
MIN_NON_WHITESPACE_CHARS = 1

# Resolve repository root relative to this module (<repo>/src/spamshield/config.py)
DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(os.environ.get("SPAMSHIELD_ROOT", DEFAULT_PROJECT_ROOT)).resolve()

DATA_DIR = PROJECT_ROOT / "data"
UCI_DATASET_PATH = DATA_DIR / "SMSSpamCollection"
LEGACY_CSV_PATH = DATA_DIR / "spam.csv"

LEGACY_DIR = PROJECT_ROOT / "legacy"
LEGACY_MODELS_DIR = LEGACY_DIR / "models"
LEGACY_CLASSIFIER_PATH = LEGACY_MODELS_DIR / "hamvsspamclassifier.pkl"
LEGACY_WORD2VEC_PATH = LEGACY_MODELS_DIR / "hamvsspamword2vec.model"

ARTIFACTS_DIR = Path(
    os.environ.get("SPAMSHIELD_ARTIFACTS_DIR", PROJECT_ROOT / "artifacts")
).resolve()
PIPELINE_ARTIFACT_PATH = ARTIFACTS_DIR / "spamshield_pipeline.joblib"
METADATA_ARTIFACT_PATH = ARTIFACTS_DIR / "model_metadata.json"
PREPROCESSING_CONFIG_PATH = ARTIFACTS_DIR / "preprocessing_config.json"

DOCS_DIR = PROJECT_ROOT / "docs"
EVALUATION_DIR = DOCS_DIR / "evaluation"
FIGURES_DIR = DOCS_DIR / "figures"

LABEL_HAM = 0
LABEL_SPAM = 1
LABEL_NAMES: dict[int, str] = {LABEL_HAM: "ham", LABEL_SPAM: "spam"}


@dataclass(frozen=True)
class PreprocessingConfig:
    """Serializable preprocessing configuration shared by training and inference."""

    repair_mojibake: bool = True
    unescape_html: bool = True
    replace_entities: bool = True
    lowercase: bool = True
    max_chars: int = MAX_INPUT_CHARS

    def to_dict(self) -> dict[str, bool | int]:
        return asdict(self)
