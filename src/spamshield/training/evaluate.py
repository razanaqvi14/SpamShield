"""Evaluation metrics, threshold tuning, calibration, latency profiling, and plots."""

from __future__ import annotations

import math
import time
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from sklearn.base import BaseEstimator
from sklearn.calibration import calibration_curve
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_recall_curve,
    precision_score,
    recall_score,
    roc_auc_score,
    roc_curve,
)

from spamshield.config import LABEL_HAM, LABEL_SPAM

sns.set_theme(style="whitegrid")


def compute_binary_metrics(
    y_true: np.ndarray,
    y_prob_spam: np.ndarray,
    *,
    threshold: float = 0.5,
) -> dict[str, Any]:
    """Compute comprehensive imbalanced-classification metrics."""
    y_true = np.asarray(y_true, dtype=np.int64)
    y_prob = np.asarray(y_prob_spam, dtype=np.float64)
    if not np.all(np.isfinite(y_prob)):
        raise ValueError("Predicted probabilities contain NaN or Inf values.")
    y_pred = (y_prob >= threshold).astype(np.int64)

    cm = confusion_matrix(y_true, y_pred, labels=[LABEL_HAM, LABEL_SPAM])
    tn, fp, fn, tp = (int(v) for v in cm.ravel())
    ham_fpr = fp / (fp + tn) if (fp + tn) > 0 else 0.0

    return {
        "threshold": round(float(threshold), 4),
        "support_total": int(len(y_true)),
        "support_ham": int(tn + fp),
        "support_spam": int(tp + fn),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision_spam": round(
            float(precision_score(y_true, y_pred, pos_label=LABEL_SPAM, zero_division=0)), 4
        ),
        "recall_spam": round(
            float(recall_score(y_true, y_pred, pos_label=LABEL_SPAM, zero_division=0)), 4
        ),
        "f1_spam": round(float(f1_score(y_true, y_pred, pos_label=LABEL_SPAM, zero_division=0)), 4),
        "precision_ham": round(
            float(precision_score(y_true, y_pred, pos_label=LABEL_HAM, zero_division=0)), 4
        ),
        "recall_ham": round(
            float(recall_score(y_true, y_pred, pos_label=LABEL_HAM, zero_division=0)), 4
        ),
        "f1_ham": round(float(f1_score(y_true, y_pred, pos_label=LABEL_HAM, zero_division=0)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(
            float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4
        ),
        "roc_auc": round(float(roc_auc_score(y_true, y_prob)), 4),
        "pr_auc": round(float(average_precision_score(y_true, y_prob)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "ham_false_positive_rate": round(float(ham_fpr), 4),
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }


def tune_decision_threshold(
    y_true: np.ndarray,
    y_oof_prob_spam: np.ndarray,
    *,
    max_ham_fpr: float = 0.015,
    min_threshold: float = 0.15,
    max_threshold: float = 0.85,
    steps: int = 141,
) -> tuple[float, list[dict[str, float]]]:
    """Select decision threshold strictly from CV out-of-fold probabilities.

    Maximizes Spam F1 subject to keeping ham false-positive rate <= max_ham_fpr
    (falls back to unconstrained best Spam F1 if no threshold meets the cap).
    """
    y_true = np.asarray(y_true, dtype=np.int64)
    y_prob = np.asarray(y_oof_prob_spam, dtype=np.float64)
    grid = np.linspace(min_threshold, max_threshold, steps)

    curve_rows: list[dict[str, float]] = []
    best_constrained: tuple[float, float, float] | None = None  # (f1, -fpr, thr)
    best_unconstrained: tuple[float, float, float] | None = None

    for thr in grid:
        y_pred = (y_prob >= thr).astype(np.int64)
        prec = float(precision_score(y_true, y_pred, pos_label=LABEL_SPAM, zero_division=0))
        rec = float(recall_score(y_true, y_pred, pos_label=LABEL_SPAM, zero_division=0))
        f1 = float(f1_score(y_true, y_pred, pos_label=LABEL_SPAM, zero_division=0))
        tn, fp, _, _ = confusion_matrix(y_true, y_pred, labels=[LABEL_HAM, LABEL_SPAM]).ravel()
        fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0

        curve_rows.append(
            {
                "threshold": round(float(thr), 4),
                "precision_spam": round(prec, 4),
                "recall_spam": round(rec, 4),
                "f1_spam": round(f1, 4),
                "ham_fpr": round(fpr, 4),
            }
        )

        # Tie-break toward lower FPR, then closer to 0.5
        cand_key = (f1, -fpr, -abs(float(thr) - 0.5))
        if best_unconstrained is None or cand_key > best_unconstrained:
            best_unconstrained = (f1, -fpr, float(thr))
        if fpr <= max_ham_fpr and (best_constrained is None or cand_key > best_constrained):
            best_constrained = (f1, -fpr, float(thr))

    # Extract actual threshold from the best record
    best_row_pool = [r for r in curve_rows if r["ham_fpr"] <= max_ham_fpr] or curve_rows
    best_row = max(
        best_row_pool,
        key=lambda r: (r["f1_spam"], -r["ham_fpr"], -abs(r["threshold"] - 0.5)),
    )
    return float(best_row["threshold"]), curve_rows


def benchmark_inference_latency(
    pipeline: BaseEstimator,
    sample_messages: list[str],
    *,
    warmup: int = 10,
    runs: int = 200,
) -> dict[str, float]:
    """Measure single-message CPU inference latency in milliseconds."""
    if not sample_messages:
        return {"median_ms": 0.0, "p95_ms": 0.0, "mean_ms": 0.0}

    for i in range(warmup):
        pipeline.predict_proba([sample_messages[i % len(sample_messages)]])

    timings_ms: list[float] = []
    for i in range(runs):
        msg = sample_messages[i % len(sample_messages)]
        t0 = time.perf_counter()
        pipeline.predict_proba([msg])
        timings_ms.append((time.perf_counter() - t0) * 1000.0)

    arr = np.asarray(timings_ms, dtype=np.float64)
    return {
        "median_ms": round(float(np.median(arr)), 3),
        "p95_ms": round(float(np.percentile(arr, 95)), 3),
        "mean_ms": round(float(np.mean(arr)), 3),
        "runs": runs,
    }


def collect_error_analysis(
    messages: list[str],
    y_true: np.ndarray,
    y_prob_spam: np.ndarray,
    *,
    threshold: float,
    max_examples: int = 25,
) -> dict[str, Any]:
    """Collect false positives and false negatives for transparent error review."""
    fps: list[dict[str, Any]] = []
    fns: list[dict[str, Any]] = []

    for msg, truth, prob in zip(messages, y_true, y_prob_spam, strict=True):
        pred = 1 if prob >= threshold else 0
        if truth == 0 and pred == 1:
            fps.append({"message": msg[:240], "spam_probability": round(float(prob), 4)})
        elif truth == 1 and pred == 0:
            fns.append({"message": msg[:240], "spam_probability": round(float(prob), 4)})

    fps.sort(key=lambda r: r["spam_probability"], reverse=True)
    fns.sort(key=lambda r: r["spam_probability"])
    return {
        "false_positive_count": len(fps),
        "false_negative_count": len(fns),
        "false_positives": fps[:max_examples],
        "false_negatives": fns[:max_examples],
    }


def plot_cv_comparison(cv_df: pd.DataFrame, output_path: Path) -> None:
    """Save horizontal bar chart comparing CV Spam F1, Recall, Precision, and PR-AUC."""
    ordered = cv_df.sort_values("cv_f1_spam_mean", ascending=True).reset_index(drop=True)
    y = np.arange(len(ordered))
    height = 0.25

    fig, ax = plt.subplots(figsize=(10.5, max(5.0, len(ordered) * 0.55)))
    ax.barh(y + height, ordered["cv_f1_spam_mean"], height=height, label="Spam F1", color="#2563eb")
    ax.barh(y, ordered["cv_recall_spam_mean"], height=height, label="Spam Recall", color="#16a34a")
    ax.barh(y - height, ordered["cv_pr_auc_mean"], height=height, label="PR-AUC", color="#9333ea")

    for idx, row in ordered.iterrows():
        ax.text(
            min(float(row["cv_f1_spam_mean"]) + 0.005, 1.005),
            idx + height,
            f"{row['cv_f1_spam_mean']:.3f}",
            va="center",
            fontsize=8,
            color="#1e3a8a",
        )

    ax.set_yticks(y)
    ax.set_yticklabels(ordered["model"])
    ax.set_xlim(0.70, 1.05)
    ax.set_xlabel("Score (5-fold Stratified CV Mean)")
    ax.set_title("SpamShield Leak-Free Model Comparison (Train Split CV Only)")
    ax.legend(loc="lower right")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def plot_confusion_matrix(
    metrics: dict[str, Any],
    model_name: str,
    output_path: Path,
) -> None:
    """Save annotated confusion matrix (counts + row percentages)."""
    cm = metrics["confusion_matrix"]
    matrix = np.array([[cm["tn"], cm["fp"]], [cm["fn"], cm["tp"]]], dtype=np.int64)
    row_sums = matrix.sum(axis=1, keepdims=True)
    pct = (
        np.divide(matrix, row_sums, out=np.zeros_like(matrix, dtype=float), where=row_sums != 0)
        * 100
    )

    labels = np.array([[f"{matrix[i, j]}\n({pct[i, j]:.1f}%)" for j in range(2)] for i in range(2)])

    fig, ax = plt.subplots(figsize=(5.5, 4.6))
    sns.heatmap(
        matrix,
        annot=labels,
        fmt="",
        cmap="Blues",
        cbar=False,
        xticklabels=["Ham (0)", "Spam (1)"],
        yticklabels=["Ham (0)", "Spam (1)"],
        ax=ax,
    )
    ax.set_xlabel("Predicted Label")
    ax.set_ylabel("True Label")
    ax.set_title(
        f"Held-Out Test Confusion Matrix — {model_name}\n"
        f"(Threshold={metrics['threshold']:.3f}, Spam F1={metrics['f1_spam']:.4f})"
    )
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def plot_pr_roc_curves(
    y_true: np.ndarray,
    y_prob_spam: np.ndarray,
    model_name: str,
    output_path: Path,
) -> None:
    """Save side-by-side Precision-Recall and ROC curves."""
    precision, recall, _ = precision_recall_curve(y_true, y_prob_spam)
    pr_auc = average_precision_score(y_true, y_prob_spam)
    fpr, tpr, _ = roc_curve(y_true, y_prob_spam)
    roc_auc = roc_auc_score(y_true, y_prob_spam)

    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.4))
    axes[0].plot(recall, precision, color="#2563eb", lw=2, label=f"PR-AUC = {pr_auc:.4f}")
    axes[0].set_title(f"Precision-Recall Curve ({model_name})")
    axes[0].set_xlabel("Recall (Spam)")
    axes[0].set_ylabel("Precision (Spam)")
    axes[0].set_xlim(0, 1.02)
    axes[0].set_ylim(0, 1.02)
    axes[0].legend(loc="lower left")

    axes[1].plot(fpr, tpr, color="#16a34a", lw=2, label=f"ROC-AUC = {roc_auc:.4f}")
    axes[1].plot([0, 1], [0, 1], color="#94a3b8", linestyle="--", lw=1)
    axes[1].set_title(f"ROC Curve ({model_name})")
    axes[1].set_xlabel("False Positive Rate (Ham)")
    axes[1].set_ylabel("True Positive Rate (Spam)")
    axes[1].set_xlim(0, 1.02)
    axes[1].set_ylim(0, 1.02)
    axes[1].legend(loc="lower right")

    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def plot_calibration_curve(
    y_true: np.ndarray,
    y_prob_spam: np.ndarray,
    model_name: str,
    output_path: Path,
) -> None:
    """Save probability calibration reliability diagram."""
    frac_pos, mean_pred = calibration_curve(y_true, y_prob_spam, n_bins=10, strategy="quantile")
    brier = brier_score_loss(y_true, y_prob_spam)

    fig, ax = plt.subplots(figsize=(5.8, 4.6))
    ax.plot([0, 1], [0, 1], linestyle="--", color="#64748b", label="Perfect calibration")
    ax.plot(
        mean_pred,
        frac_pos,
        marker="o",
        color="#2563eb",
        lw=2,
        label=f"{model_name} (Brier={brier:.4f})",
    )
    ax.set_xlabel("Mean Predicted Spam Probability")
    ax.set_ylabel("Observed Spam Fraction")
    ax.set_title("Probability Calibration (Held-Out Test)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def plot_threshold_tradeoff(
    curve_rows: list[dict[str, float]],
    selected_threshold: float,
    model_name: str,
    output_path: Path,
) -> None:
    """Plot Spam Precision/Recall/F1 and Ham FPR across CV OOF thresholds."""
    df = pd.DataFrame(curve_rows)
    fig, ax = plt.subplots(figsize=(8.0, 4.5))
    ax.plot(df["threshold"], df["precision_spam"], label="Spam Precision", color="#2563eb", lw=2)
    ax.plot(df["threshold"], df["recall_spam"], label="Spam Recall", color="#16a34a", lw=2)
    ax.plot(df["threshold"], df["f1_spam"], label="Spam F1", color="#9333ea", lw=2)
    ax.plot(
        df["threshold"], df["ham_fpr"], label="Ham FPR", color="#dc2626", lw=1.6, linestyle="--"
    )
    ax.axvline(
        selected_threshold,
        color="#0f172a",
        linestyle=":",
        lw=1.8,
        label=f"Selected = {selected_threshold:.3f}",
    )
    ax.set_xlabel("Decision Threshold (P(spam))")
    ax.set_ylabel("Score / Rate")
    ax.set_ylim(-0.02, 1.03)
    ax.set_title(f"Threshold Trade-off on Train CV Out-of-Fold Probabilities — {model_name}")
    ax.legend(loc="center right")
    fig.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def safe_artifact_size_kb(pipeline: BaseEstimator, tmp_dir: Path) -> float:
    """Estimate compressed serialized artifact size in KB."""
    import joblib

    tmp_dir.mkdir(parents=True, exist_ok=True)
    probe = tmp_dir / "_size_probe.joblib"
    try:
        joblib.dump(pipeline, probe, compress=3)
        return round(probe.stat().st_size / 1024.0, 2)
    finally:
        probe.unlink(missing_ok=True)


def round_metric_summary(values: list[float]) -> tuple[float, float]:
    if not values:
        return 0.0, 0.0
    arr = np.asarray(values, dtype=np.float64)
    mean = float(np.mean(arr))
    std = float(np.std(arr))
    return (
        round(mean, 4) if math.isfinite(mean) else 0.0,
        round(std, 4) if math.isfinite(std) else 0.0,
    )
