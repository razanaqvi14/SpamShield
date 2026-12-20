"""Tests for atomic artifact persistence, checksum verification, and metadata completeness."""

from __future__ import annotations

from pathlib import Path

import pytest
from sklearn.dummy import DummyClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import Pipeline

from spamshield.config import (
    METADATA_ARTIFACT_PATH,
    PIPELINE_ARTIFACT_PATH,
    PreprocessingConfig,
)
from spamshield.serialization import ArtifactError, load_artifacts, save_artifacts


def test_save_and_load_roundtrip(tmp_path: Path) -> None:
    pipe = Pipeline([("vec", TfidfVectorizer()), ("clf", DummyClassifier(strategy="prior"))])
    pipe.fit(["hello world", "free prize now"], [0, 1])

    p_path = tmp_path / "model.joblib"
    m_path = tmp_path / "meta.json"
    c_path = tmp_path / "prep.json"
    save_artifacts(
        pipe,
        {"model_version": "test-1.0", "selected_model": "dummy"},
        PreprocessingConfig(),
        pipeline_path=p_path,
        metadata_path=m_path,
        preprocessing_path=c_path,
    )

    loaded_pipe, loaded_meta = load_artifacts(
        pipeline_path=p_path,
        metadata_path=m_path,
        verify_checksum=True,
    )
    assert loaded_meta["model_version"] == "test-1.0"
    assert "sha256" in loaded_meta["artifact"]
    assert "scikit_learn" in loaded_meta["dependencies"]
    assert loaded_pipe.predict(["free prize"])[0] in (0, 1)


def test_load_artifacts_detects_checksum_tampering(tmp_path: Path) -> None:
    pipe = Pipeline([("vec", TfidfVectorizer()), ("clf", DummyClassifier())])
    pipe.fit(["hello friend", "free prize"], [0, 1])

    p_path = tmp_path / "model.joblib"
    m_path = tmp_path / "meta.json"
    c_path = tmp_path / "prep.json"
    save_artifacts(
        pipe,
        {"model_version": "test"},
        PreprocessingConfig(),
        pipeline_path=p_path,
        metadata_path=m_path,
        preprocessing_path=c_path,
    )
    # Tamper with artifact bytes
    p_path.write_bytes(p_path.read_bytes() + b"corrupt")

    with pytest.raises(ArtifactError, match="checksum mismatch"):
        load_artifacts(pipeline_path=p_path, metadata_path=m_path, verify_checksum=True)


def test_production_artifacts_exist_and_verify() -> None:
    pipe, meta = load_artifacts(
        pipeline_path=PIPELINE_ARTIFACT_PATH,
        metadata_path=METADATA_ARTIFACT_PATH,
        verify_checksum=True,
    )
    assert hasattr(pipe, "predict_proba")
    for key in (
        "model_version",
        "selected_model",
        "decision_threshold",
        "probability_calibrated",
        "training_config",
        "metrics",
        "artifact",
        "dependencies",
    ):
        assert key in meta
    # Confirm Render-friendly artifact footprint (< 2 MB)
    assert meta["artifact"]["size_bytes"] < 2 * 1024 * 1024
