"""Safe atomic serialization, integrity hashing, and loading for model artifacts."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import tempfile
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import scipy
import sklearn
from sklearn.base import BaseEstimator

from spamshield.config import (
    METADATA_ARTIFACT_PATH,
    PIPELINE_ARTIFACT_PATH,
    PREPROCESSING_CONFIG_PATH,
    PreprocessingConfig,
)


class ArtifactError(RuntimeError):
    """Raised when saving, validating, or loading a model artifact fails."""


def sha256_file(path: Path) -> str:
    """Compute hex SHA-256 checksum for a file."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def collect_runtime_versions() -> dict[str, str]:
    """Capture dependency versions for artifact compatibility tracking."""
    return {
        "python": platform.python_version(),
        "scikit_learn": sklearn.__version__,
        "numpy": np.__version__,
        "scipy": scipy.__version__,
        "joblib": joblib.__version__,
    }


def _atomic_write_bytes(path: Path, writer_fn: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        writer_fn(tmp_path)
        os.replace(tmp_path, path)
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def save_artifacts(
    pipeline: BaseEstimator,
    metadata: dict[str, Any],
    preprocessing_config: PreprocessingConfig,
    *,
    pipeline_path: Path = PIPELINE_ARTIFACT_PATH,
    metadata_path: Path = METADATA_ARTIFACT_PATH,
    preprocessing_path: Path = PREPROCESSING_CONFIG_PATH,
) -> dict[str, str]:
    """Persist pipeline, preprocessing config, and enriched metadata atomically."""
    _atomic_write_bytes(pipeline_path, lambda p: joblib.dump(pipeline, p, compress=3))
    artifact_sha256 = sha256_file(pipeline_path)
    artifact_size_bytes = pipeline_path.stat().st_size

    prep_payload = preprocessing_config.to_dict()
    _atomic_write_bytes(
        preprocessing_path,
        lambda p: p.write_text(json.dumps(prep_payload, indent=2), encoding="utf-8"),
    )

    enriched_metadata = {
        **metadata,
        "artifact": {
            "filename": pipeline_path.name,
            "sha256": artifact_sha256,
            "size_bytes": artifact_size_bytes,
            "size_kb": round(artifact_size_bytes / 1024, 2),
        },
        "preprocessing_config": prep_payload,
        "dependencies": collect_runtime_versions(),
    }
    _atomic_write_bytes(
        metadata_path,
        lambda p: p.write_text(json.dumps(enriched_metadata, indent=2), encoding="utf-8"),
    )
    return {
        "pipeline_path": str(pipeline_path),
        "metadata_path": str(metadata_path),
        "preprocessing_path": str(preprocessing_path),
        "sha256": artifact_sha256,
    }


def load_artifacts(
    *,
    pipeline_path: Path = PIPELINE_ARTIFACT_PATH,
    metadata_path: Path = METADATA_ARTIFACT_PATH,
    verify_checksum: bool = True,
) -> tuple[BaseEstimator, dict[str, Any]]:
    """Load and verify the serialized production pipeline and metadata."""
    if not pipeline_path.exists():
        raise ArtifactError(f"Model pipeline artifact not found: {pipeline_path}")
    if not metadata_path.exists():
        raise ArtifactError(f"Model metadata artifact not found: {metadata_path}")

    try:
        metadata: dict[str, Any] = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ArtifactError(f"Invalid JSON in metadata file {metadata_path}: {exc}") from exc

    expected_sha = metadata.get("artifact", {}).get("sha256")
    if verify_checksum and expected_sha:
        actual_sha = sha256_file(pipeline_path)
        if actual_sha != expected_sha:
            raise ArtifactError(
                f"Artifact checksum mismatch for {pipeline_path.name}: "
                f"expected {expected_sha[:12]}..., got {actual_sha[:12]}..."
            )

    try:
        pipeline: BaseEstimator = joblib.load(pipeline_path)
    except Exception as exc:
        raise ArtifactError(f"Failed to deserialize pipeline {pipeline_path}: {exc}") from exc

    if not hasattr(pipeline, "predict"):
        raise ArtifactError(f"Loaded object from {pipeline_path} lacks a .predict() method.")

    return pipeline, metadata
