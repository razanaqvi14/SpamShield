"""Leak-free stratified cross-validation benchmarking for SpamShield candidates."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedKFold

from spamshield.config import (
    CV_FOLDS,
    EVALUATION_DIR,
    FIGURES_DIR,
    RANDOM_SEED,
    PreprocessingConfig,
)
from spamshield.training.candidates import CANDIDATE_SPECS, build_candidate_pipeline
from spamshield.training.evaluate import (
    compute_binary_metrics,
    plot_cv_comparison,
    round_metric_summary,
    safe_artifact_size_kb,
)


def run_cv_benchmark(
    train_df: pd.DataFrame,
    prep_cfg: PreprocessingConfig,
    *,
    candidate_names: list[str] | None = None,
    n_splits: int = CV_FOLDS,
    random_state: int = RANDOM_SEED,
    save_outputs: bool = True,
    evaluation_dir: Path = EVALUATION_DIR,
    figures_dir: Path = FIGURES_DIR,
) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
    """Evaluate all candidates strictly on the training split with zero leakage.

    Every vectorizer, scaler, SVD, and classifier is fit strictly inside each fold.
    Returns (summary_df, oof_probs_by_model).
    """
    specs = [
        spec for spec in CANDIDATE_SPECS if candidate_names is None or spec.name in candidate_names
    ]
    if not specs:
        raise ValueError("No matching candidate models selected for benchmarking.")

    x_all = train_df["message"].tolist()
    y_all = train_df["label"].to_numpy(dtype=np.int64)
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)
    splits = list(skf.split(x_all, y_all))

    rows: list[dict[str, Any]] = []
    oof_probs: dict[str, np.ndarray] = {}

    for spec in specs:
        fold_metrics: list[dict[str, Any]] = []
        oof = np.zeros(len(y_all), dtype=np.float64)
        t_start = time.perf_counter()

        for train_idx, val_idx in splits:
            x_tr = [x_all[i] for i in train_idx]
            y_tr = y_all[train_idx]
            x_va = [x_all[i] for i in val_idx]
            y_va = y_all[val_idx]

            pipe = build_candidate_pipeline(spec.name, prep_cfg, random_state=random_state)
            pipe.fit(x_tr, y_tr)
            probs = np.asarray(pipe.predict_proba(x_va), dtype=np.float64)[:, 1]
            oof[val_idx] = probs
            fold_metrics.append(compute_binary_metrics(y_va, probs, threshold=0.5))

        cv_seconds = round(time.perf_counter() - t_start, 2)

        # Estimate artifact size on a full train fit
        full_pipe = build_candidate_pipeline(spec.name, prep_cfg, random_state=random_state)
        full_pipe.fit(x_all, y_all)
        size_kb = safe_artifact_size_kb(full_pipe, evaluation_dir / ".probe")

        metric_keys = [
            "accuracy",
            "precision_spam",
            "recall_spam",
            "f1_spam",
            "precision_ham",
            "recall_ham",
            "f1_ham",
            "macro_f1",
            "weighted_f1",
            "roc_auc",
            "pr_auc",
            "brier_score",
            "ham_false_positive_rate",
        ]
        summary_row: dict[str, Any] = {
            "model": spec.name,
            "family": spec.family,
            "description": spec.description,
            "artifact_size_kb": size_kb,
            "cv_fit_seconds": cv_seconds,
        }
        for key in metric_keys:
            mean, std = round_metric_summary([float(m[key]) for m in fold_metrics])
            summary_row[f"cv_{key}_mean"] = mean
            summary_row[f"cv_{key}_std"] = std

        rows.append(summary_row)
        oof_probs[spec.name] = oof

    cv_df = (
        pd.DataFrame(rows)
        .sort_values(
            by=["cv_f1_spam_mean", "cv_pr_auc_mean", "artifact_size_kb"],
            ascending=[False, False, True],
        )
        .reset_index(drop=True)
    )

    if save_outputs:
        evaluation_dir.mkdir(parents=True, exist_ok=True)
        cv_df.to_csv(evaluation_dir / "cv_results.csv", index=False)
        (evaluation_dir / "cv_results.json").write_text(
            json.dumps(cv_df.to_dict(orient="records"), indent=2),
            encoding="utf-8",
        )
        plot_cv_comparison(cv_df, figures_dir / "model_comparison_cv.png")

    return cv_df, oof_probs


def run_optional_w2v_rf_cv_baseline(
    train_df: pd.DataFrame,
    *,
    n_splits: int = CV_FOLDS,
    random_state: int = RANDOM_SEED,
) -> dict[str, Any] | None:
    """Reproduce the legacy Word2Vec + RandomForest architecture strictly WITHOUT leakage.

    Requires optional `gensim` package. Uses fixed single-pass training,
    min_count=2, workers=1 (deterministic), and OOV zero-vector safety inside each fold.
    Returns None gracefully if `gensim` is not installed.
    """
    try:
        from gensim.models import Word2Vec
        from sklearn.ensemble import RandomForestClassifier
        from sklearn.pipeline import Pipeline
        from sklearn.preprocessing import MinMaxScaler
    except ImportError:
        return None

    import re

    def _legacy_clean(text: str) -> list[str]:
        text = re.sub(r"(?<=\d)\.(?=\d)", "", text)
        text = re.sub(r"(?<=\w)\\'(?=\w)", "", text)
        text = re.sub(r"(?<=\w)\'(?=\w)", "", text)
        text = re.sub(r"&lt;#&gt;", "", text)
        text = re.sub(r"[^a-zA-Z0-9\s]", " ", text)
        text = re.sub(r"\s+", " ", text).lower().strip()
        return [tok for tok in text.split() if tok]

    def _avg_vec(tokens: list[str], w2v: Any, dim: int = 100) -> np.ndarray:
        vecs = [w2v.wv[tok] for tok in tokens if tok in w2v.wv]
        if not vecs:
            return np.zeros(dim, dtype=np.float32)
        return np.mean(vecs, axis=0).astype(np.float32)

    x_all = train_df["message"].tolist()
    y_all = train_df["label"].to_numpy(dtype=np.int64)
    skf = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=random_state)

    fold_metrics: list[dict[str, Any]] = []
    t_start = time.perf_counter()

    for train_idx, val_idx in skf.split(x_all, y_all):
        tr_tokens = [_legacy_clean(x_all[i]) for i in train_idx]
        va_tokens = [_legacy_clean(x_all[i]) for i in val_idx]
        y_tr = y_all[train_idx]
        y_va = y_all[val_idx]

        # Fit Word2Vec STRICTLY on training fold (no leakage, single pass, deterministic seed)
        w2v = Word2Vec(
            sentences=tr_tokens,
            vector_size=100,
            window=5,
            min_count=2,
            workers=1,
            seed=random_state,
            epochs=5,
        )
        x_tr_vec = np.vstack([_avg_vec(t, w2v) for t in tr_tokens])
        x_va_vec = np.vstack([_avg_vec(t, w2v) for t in va_tokens])

        # Balanced class weighting replaces unseeded RandomOverSampler
        pipe = Pipeline(
            [
                ("scaler", MinMaxScaler()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=100,
                        class_weight="balanced",
                        random_state=random_state,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
        pipe.fit(x_tr_vec, y_tr)
        probs = np.asarray(pipe.predict_proba(x_va_vec), dtype=np.float64)[:, 1]
        fold_metrics.append(compute_binary_metrics(y_va, probs, threshold=0.5))

    elapsed = round(time.perf_counter() - t_start, 2)
    row: dict[str, Any] = {
        "model": "legacy_w2v_rf_leakfree",
        "family": "word2vec_tree",
        "description": "Leak-free Word2Vec (100d, single-pass, min_count=2) + MinMaxScaler + RandomForest(balanced)",
        "cv_fit_seconds": elapsed,
    }
    for key in (
        "accuracy",
        "precision_spam",
        "recall_spam",
        "f1_spam",
        "precision_ham",
        "recall_ham",
        "f1_ham",
        "macro_f1",
        "weighted_f1",
        "roc_auc",
        "pr_auc",
        "brier_score",
        "ham_false_positive_rate",
    ):
        mean, std = round_metric_summary([float(m[key]) for m in fold_metrics])
        row[f"cv_{key}_mean"] = mean
        row[f"cv_{key}_std"] = std
    return row
