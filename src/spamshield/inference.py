"""Production CPU inference wrapper for SpamShield.

Loads the serialized scikit-learn pipeline and metadata directly from artifacts/
without accessing any training dataset or downloading external resources.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import numpy as np
from sklearn.base import BaseEstimator

from spamshield.config import (
    LABEL_HAM,
    LABEL_NAMES,
    LABEL_SPAM,
    MAX_INPUT_CHARS,
    METADATA_ARTIFACT_PATH,
    PIPELINE_ARTIFACT_PATH,
)
from spamshield.preprocessing import extract_signal_flags
from spamshield.serialization import ArtifactError, load_artifacts


class InvalidInputError(ValueError):
    """Raised when an inference request message fails input validation."""


@dataclass(frozen=True)
class PredictionResult:
    """Structured prediction payload suitable for CLI, tests, and Phase 3 API."""

    label: str
    is_spam: bool
    spam_probability: float
    ham_probability: float
    threshold: float
    confidence_tier: str
    probability_calibrated: bool
    truncated: bool
    original_char_count: int
    model_version: str
    model_name: str
    signals: list[dict[str, Any]]
    top_terms: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _confidence_tier(spam_prob: float, threshold: float) -> str:
    distance = abs(spam_prob - threshold)
    if distance >= 0.30:
        return "high"
    if distance >= 0.12:
        return "medium"
    return "low"


def _resolve_linear_explainer(pipeline: BaseEstimator) -> tuple[np.ndarray, np.ndarray] | None:
    """Return (feature_names, coef) for linear pipelines, or None if unsupported.

    Handles direct linear estimators (``LogisticRegression``, ``MultinomialNB``) and
    ``CalibratedClassifierCV`` wrapping a linear estimator (``LinearSVC``), averaging the
    coefficient vectors across calibration folds. This is relatively expensive (~30 ms for
    20k features), so callers should compute it once and cache it.
    """
    try:
        features = pipeline.named_steps.get("features")
        classifier = pipeline.named_steps.get("classifier")
        if features is None or classifier is None:
            return None
        feature_names = np.asarray(features.get_feature_names_out(), dtype=object)

        coef: np.ndarray | None = None
        if hasattr(classifier, "coef_"):
            coef = np.asarray(classifier.coef_, dtype=np.float64).ravel()
        elif hasattr(classifier, "calibrated_classifiers_"):
            fold_coefs = [
                np.asarray(cc.estimator.coef_, dtype=np.float64).ravel()
                for cc in classifier.calibrated_classifiers_
                if hasattr(cc, "estimator") and hasattr(cc.estimator, "coef_")
            ]
            if fold_coefs:
                coef = np.mean(fold_coefs, axis=0)

        if coef is None or coef.shape[0] != feature_names.shape[0]:
            return None
        return feature_names, coef
    except Exception:
        return None


def _extract_top_terms(
    pipeline: BaseEstimator,
    text: str,
    max_terms: int = 5,
    *,
    explainer: tuple[np.ndarray, np.ndarray] | None = None,
) -> list[dict[str, Any]]:
    """Attribute top word-level contributors (TF-IDF value x linear coefficient).

    Character n-gram features are skipped because they are not human-readable.
    Explanation is strictly best-effort and must never break core prediction.
    """
    try:
        resolved = explainer if explainer is not None else _resolve_linear_explainer(pipeline)
        if resolved is None:
            return []
        feature_names, coef = resolved

        x_vec = pipeline.named_steps["features"].transform([text])
        row = x_vec.tocsr() if hasattr(x_vec, "tocsr") else x_vec
        indices = row.indices if hasattr(row, "indices") else np.nonzero(row)[1]
        values = row.data if hasattr(row, "data") else np.asarray(row)[0, indices]
        if len(indices) == 0:
            return []

        contribs = values * coef[indices]
        order = np.argsort(np.abs(contribs))[::-1]
        top: list[dict[str, Any]] = []
        for pos in order:
            idx = int(indices[pos])
            raw_name = str(feature_names[idx])
            if raw_name.startswith("char__"):
                continue
            score = float(contribs[pos])
            if not math.isfinite(score) or abs(score) < 1e-6:
                continue
            top.append(
                {
                    "feature": raw_name.split("__", 1)[-1],
                    "direction": "spam" if score > 0 else "ham",
                    "weight": round(score, 4),
                }
            )
            if len(top) >= max_terms:
                break
        return top
    except Exception:
        return []


class SpamShieldPredictor:
    """Stateless, thread-safe CPU predictor backed by a single sklearn Pipeline."""

    def __init__(
        self,
        pipeline: BaseEstimator,
        metadata: dict[str, Any],
        *,
        threshold: float | None = None,
    ) -> None:
        self.pipeline = pipeline
        self.metadata = metadata
        self.model_version = str(metadata.get("model_version", "unknown"))
        self.model_name = str(metadata.get("selected_model", "unknown"))
        self.threshold = float(
            threshold if threshold is not None else metadata.get("decision_threshold", 0.5)
        )
        if not (0.0 < self.threshold < 1.0):
            raise ArtifactError(f"Decision threshold must be in (0, 1), got {self.threshold}")
        self.probability_calibrated = bool(metadata.get("probability_calibrated", False))
        prep_cfg = metadata.get("preprocessing_config", {})
        self.max_chars = int(prep_cfg.get("max_chars", MAX_INPUT_CHARS))
        self.repair_mojibake = bool(prep_cfg.get("repair_mojibake", True))
        self.unescape_html = bool(prep_cfg.get("unescape_html", True))

        # Feature names + averaged coefficients are fixed for a fitted pipeline: resolve once.
        self._explainer = _resolve_linear_explainer(self.pipeline)

        if not hasattr(self.pipeline, "predict_proba"):
            raise ArtifactError(
                "Production pipeline must expose calibrated predict_proba(); "
                "raw decision scores must never be returned as probabilities."
            )

    @classmethod
    def from_artifacts(
        cls,
        *,
        pipeline_path: Path = PIPELINE_ARTIFACT_PATH,
        metadata_path: Path = METADATA_ARTIFACT_PATH,
        verify_checksum: bool = True,
        threshold: float | None = None,
    ) -> SpamShieldPredictor:
        """Instantiate predictor strictly from exported production artifacts."""
        pipeline, metadata = load_artifacts(
            pipeline_path=pipeline_path,
            metadata_path=metadata_path,
            verify_checksum=verify_checksum,
        )
        return cls(pipeline, metadata, threshold=threshold)

    def _validate_message(self, message: Any) -> tuple[str, bool, int]:
        if not isinstance(message, str):
            raise InvalidInputError(f"Message must be a string, got {type(message).__name__}.")
        orig_len = len(message)
        if not message.strip():
            raise InvalidInputError("Message must not be empty or whitespace-only.")
        truncated = orig_len > self.max_chars
        bounded = message[: self.max_chars] if truncated else message
        return bounded, truncated, orig_len

    def predict(self, message: str) -> PredictionResult:
        """Classify a single message safely with finite, calibrated probabilities."""
        bounded, truncated, orig_len = self._validate_message(message)

        probs = np.asarray(self.pipeline.predict_proba([bounded]), dtype=np.float64)
        if probs.shape != (1, 2) or not np.all(np.isfinite(probs)):
            raise RuntimeError(f"Invalid probability output from model: {probs!r}")

        ham_prob = float(np.clip(probs[0, LABEL_HAM], 0.0, 1.0))
        spam_prob = float(np.clip(probs[0, LABEL_SPAM], 0.0, 1.0))
        is_spam = spam_prob >= self.threshold
        label = LABEL_NAMES[LABEL_SPAM if is_spam else LABEL_HAM]

        signals = extract_signal_flags(
            bounded,
            repair_mojibake=self.repair_mojibake,
            unescape_html=self.unescape_html,
            max_chars=self.max_chars,
        )
        top_terms = _extract_top_terms(self.pipeline, bounded, explainer=self._explainer)

        return PredictionResult(
            label=label,
            is_spam=is_spam,
            spam_probability=round(spam_prob, 6),
            ham_probability=round(ham_prob, 6),
            threshold=round(self.threshold, 4),
            confidence_tier=_confidence_tier(spam_prob, self.threshold),
            probability_calibrated=self.probability_calibrated,
            truncated=truncated,
            original_char_count=orig_len,
            model_version=self.model_version,
            model_name=self.model_name,
            signals=signals,
            top_terms=top_terms,
        )

    def predict_batch(self, messages: list[str]) -> list[PredictionResult]:
        """Classify a list of messages sequentially with per-message validation."""
        return [self.predict(msg) for msg in messages]
