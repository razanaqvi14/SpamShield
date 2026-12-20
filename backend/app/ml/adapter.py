"""ML adapter wrapping the existing Phase 2 spamshield inference package."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from spamshield.inference import PredictionResult, SpamShieldPredictor
from spamshield.serialization import ArtifactError

logger = logging.getLogger(__name__)


class ModelService:
    """Process-singleton wrapper around Phase 2 SpamShieldPredictor."""

    def __init__(self, artifacts_dir: Path, evaluation_dir: Path, *, verify_checksum: bool = True):
        self.artifacts_dir = artifacts_dir
        self.evaluation_dir = evaluation_dir
        self.verify_checksum = verify_checksum
        self._predictor: SpamShieldPredictor | None = None
        self._load_error: str | None = None
        self._evaluation_summary: dict[str, Any] = {}

    def load(self) -> None:
        """Load production pipeline and read-only evaluation artifacts once."""
        pipeline_path = self.artifacts_dir / "spamshield_pipeline.joblib"
        metadata_path = self.artifacts_dir / "model_metadata.json"
        try:
            self._predictor = SpamShieldPredictor.from_artifacts(
                pipeline_path=pipeline_path,
                metadata_path=metadata_path,
                verify_checksum=self.verify_checksum,
            )
            self._load_error = None
            self._warm_up()
            logger.info(
                "Loaded ML model '%s' (version %s) from %s",
                self._predictor.model_name,
                self._predictor.model_version,
                pipeline_path.name,
            )
        except (ArtifactError, OSError, ValueError) as exc:
            self._predictor = None
            self._load_error = str(exc)
            logger.error("Failed to load ML artifacts: %s", exc)

        self._evaluation_summary = self._load_evaluation_summary()

    def _warm_up(self) -> None:
        """Run one throwaway prediction so the first real request isn't slowed by lazy
        numpy/scikit-learn initialisation. Never logged or persisted."""
        if self._predictor is None:
            return
        try:
            self._predictor.predict("SpamShield warm-up message 123")
        except Exception as exc:  # pragma: no cover - warm-up must never block startup
            logger.warning("Model warm-up skipped (%s).", exc.__class__.__name__)

    def _load_evaluation_summary(self) -> dict[str, Any]:
        summary: dict[str, Any] = {}
        cv_path = self.evaluation_dir / "cv_results.json"
        test_path = self.evaluation_dir / "test_evaluation.json"
        if cv_path.exists():
            try:
                summary["cv_leaderboard"] = json.loads(cv_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                logger.warning("Could not parse %s", cv_path.name)
        if test_path.exists():
            try:
                eval_data = json.loads(test_path.read_text(encoding="utf-8"))
                summary["legacy_v1_reported_metrics"] = eval_data.get("legacy_v1_reported_metrics")
                summary["error_analysis_counts"] = {
                    "false_positive_count": eval_data.get("error_analysis", {}).get(
                        "false_positive_count"
                    ),
                    "false_negative_count": eval_data.get("error_analysis", {}).get(
                        "false_negative_count"
                    ),
                }
            except json.JSONDecodeError:
                logger.warning("Could not parse %s", test_path.name)
        return summary

    @property
    def is_loaded(self) -> bool:
        return self._predictor is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    @property
    def predictor(self) -> SpamShieldPredictor:
        if self._predictor is None:
            raise RuntimeError(self._load_error or "ML model is not loaded.")
        return self._predictor

    def predict(self, message: str) -> PredictionResult:
        """Delegate inference directly to Phase 2 SpamShieldPredictor."""
        return self.predictor.predict(message)

    def model_info(self) -> dict[str, Any]:
        """Return official Phase 2 model metadata and offline evaluation results."""
        pred = self.predictor
        meta = pred.metadata
        return {
            "model_version": meta.get("model_version"),
            "selected_model": meta.get("selected_model"),
            "model_family": meta.get("model_family"),
            "description": meta.get("description"),
            "selection_reason": meta.get("selection_reason"),
            "decision_threshold": meta.get("decision_threshold"),
            "probability_calibrated": meta.get("probability_calibrated", False),
            "created_at_utc": meta.get("created_at_utc"),
            "artifact": {
                "filename": meta.get("artifact", {}).get("filename"),
                "size_kb": meta.get("artifact", {}).get("size_kb"),
                "sha256_prefix": str(meta.get("artifact", {}).get("sha256", ""))[:16],
            },
            "training_config": meta.get("training_config", {}),
            "metrics": meta.get("metrics", {}),
            "latency_cpu": meta.get("latency_cpu", {}),
            "dependencies": meta.get("dependencies", {}),
            "cv_leaderboard": self._evaluation_summary.get("cv_leaderboard", []),
            "legacy_v1_reported_metrics": self._evaluation_summary.get(
                "legacy_v1_reported_metrics"
            ),
            "error_analysis_counts": self._evaluation_summary.get("error_analysis_counts"),
        }
