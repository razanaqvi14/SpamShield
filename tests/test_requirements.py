"""Guards the production install against silently drifting from the trained artifact."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
META_TO_PACKAGE = {
    "scikit_learn": "scikit-learn",
    "numpy": "numpy",
    "scipy": "scipy",
    "joblib": "joblib",
}


def _pins() -> dict[str, str]:
    pins: dict[str, str] = {}
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        match = re.match(r"^([A-Za-z0-9_.-]+)(?:\[[^\]]+\])?==([^\s#]+)", line.strip())
        if match:
            pins[match.group(1).lower()] = match.group(2)
    return pins


def test_ml_runtime_pins_match_training_versions() -> None:
    metadata = json.loads((ROOT / "artifacts" / "model_metadata.json").read_text(encoding="utf-8"))
    trained = metadata["dependencies"]
    pins = _pins()
    for meta_key, package in META_TO_PACKAGE.items():
        assert pins.get(package) == trained[meta_key], (
            f"{package} must be pinned to {trained[meta_key]} (the version that trained the model)"
        )


def test_python_version_matches_training() -> None:
    metadata = json.loads((ROOT / "artifacts" / "model_metadata.json").read_text(encoding="utf-8"))
    assert (ROOT / ".python-version").read_text(encoding="utf-8").strip() == metadata[
        "dependencies"
    ]["python"]
    assert "value: " + metadata["dependencies"]["python"] in (ROOT / "render.yaml").read_text(
        encoding="utf-8"
    )


def test_every_runtime_dependency_is_pinned() -> None:
    lines = [
        ln.strip()
        for ln in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.strip().startswith("#")
    ]
    assert lines and all("==" in ln for ln in lines)
