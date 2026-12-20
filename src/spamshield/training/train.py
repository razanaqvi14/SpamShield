"""End-to-end reproducible Phase 2 training, selection, evaluation, and export CLI.

Usage:
    python -m spamshield.training.train
    python -m spamshield.training.train --source uci --max-ham-fpr 0.015
"""

from __future__ import annotations

import argparse
import json
from datetime import UTC, datetime
from typing import Any

import numpy as np
import pandas as pd

from spamshield.config import (
    CV_FOLDS,
    EVALUATION_DIR,
    FIGURES_DIR,
    MODEL_VERSION,
    RANDOM_SEED,
    TEST_SIZE,
    PreprocessingConfig,
)
from spamshield.data import load_dataset, prepare_clean_split
from spamshield.inference import SpamShieldPredictor
from spamshield.serialization import save_artifacts, sha256_file
from spamshield.training.benchmark import run_cv_benchmark, run_optional_w2v_rf_cv_baseline
from spamshield.training.candidates import CANDIDATE_SPEC_MAP, build_candidate_pipeline
from spamshield.training.evaluate import (
    benchmark_inference_latency,
    collect_error_analysis,
    compute_binary_metrics,
    plot_calibration_curve,
    plot_confusion_matrix,
    plot_pr_roc_curves,
    plot_threshold_tradeoff,
    tune_decision_threshold,
)


def select_best_model(
    cv_df: pd.DataFrame,
    *,
    max_artifact_kb: float = 2048.0,
    override_model: str | None = None,
) -> tuple[str, str]:
    """Select final model transparently from CV results (never using test split)."""
    if override_model:
        if override_model not in set(cv_df["model"]):
            raise ValueError(f"Requested model {override_model!r} not in benchmark results.")
        return override_model, f"Explicitly selected via --model {override_model!r}."

    eligible = cv_df[cv_df["artifact_size_kb"] <= max_artifact_kb].copy()
    if eligible.empty:
        eligible = cv_df.copy()

    # Multi-criteria ranking: Spam F1, PR-AUC, low Brier calibration loss, compact size
    eligible = eligible.sort_values(
        by=[
            "cv_f1_spam_mean",
            "cv_pr_auc_mean",
            "cv_brier_score_mean",
            "artifact_size_kb",
        ],
        ascending=[False, False, True, True],
    ).reset_index(drop=True)
    winner = eligible.iloc[0]
    name = str(winner["model"])
    reason = (
        f"Selected from {len(eligible)} Render-eligible candidates (<= {max_artifact_kb:.0f} KB) "
        f"based on highest 5-fold CV Spam F1 ({winner['cv_f1_spam_mean']:.4f}), "
        f"PR-AUC ({winner['cv_pr_auc_mean']:.4f}), Brier score ({winner['cv_brier_score_mean']:.4f}), "
        f"and compact artifact size ({winner['artifact_size_kb']:.1f} KB)."
    )
    return name, reason


def run_training_pipeline(
    *,
    source: str = "uci",
    max_ham_fpr: float = 0.015,
    override_model: str | None = None,
    include_w2v_baseline: bool = True,
) -> dict[str, Any]:
    """Run full leak-free training pipeline and export production artifacts."""
    prep_cfg = PreprocessingConfig()
    df_raw, dataset_path = load_dataset(source=source)
    dataset_sha = sha256_file(dataset_path)
    train_df, test_df, validation_report = prepare_clean_split(
        df_raw,
        test_size=TEST_SIZE,
        random_state=RANDOM_SEED,
    )

    print(
        f"[Data] Loaded {source} ({dataset_path.name}): {validation_report.raw_rows} raw -> "
        f"{validation_report.clean_rows} clean unique rows "
        f"(ham={validation_report.ham_count}, spam={validation_report.spam_count}, "
        f"ratio={validation_report.imbalance_ratio_ham_to_spam}:1)"
    )
    print(
        f"[Split] Train={len(train_df)} (spam={int(train_df['label'].sum())}), "
        f"Holdout Test={len(test_df)} (spam={int(test_df['label'].sum())})"
    )

    # Step 1: Leak-free 5-fold CV strictly on TRAIN split
    print(f"\n[Benchmark] Running {CV_FOLDS}-fold Stratified CV on training split...")
    cv_df, oof_probs = run_cv_benchmark(
        train_df,
        prep_cfg,
        n_splits=CV_FOLDS,
        random_state=RANDOM_SEED,
        save_outputs=True,
    )

    w2v_row = run_optional_w2v_rf_cv_baseline(train_df) if include_w2v_baseline else None
    if w2v_row is not None:
        print(
            f"[Legacy Baseline] Leak-free Word2Vec+RF CV: "
            f"Spam F1={w2v_row['cv_f1_spam_mean']:.4f}, "
            f"Recall={w2v_row['cv_recall_spam_mean']:.4f}, "
            f"Precision={w2v_row['cv_precision_spam_mean']:.4f}, "
            f"PR-AUC={w2v_row['cv_pr_auc_mean']:.4f}"
        )
        # Save combined benchmark table including legacy Word2Vec+RF
        combined = pd.concat([cv_df, pd.DataFrame([w2v_row])], ignore_index=True)
        combined.to_csv(EVALUATION_DIR / "cv_results_with_legacy.csv", index=False)
        (EVALUATION_DIR / "cv_results_with_legacy.json").write_text(
            json.dumps(combined.to_dict(orient="records"), indent=2),
            encoding="utf-8",
        )
    else:
        print("[Legacy Baseline] Optional `gensim` not installed; skipped Word2Vec live CV run.")

    print("\nTop CV candidates (train split only):")
    cols = [
        "model",
        "cv_f1_spam_mean",
        "cv_precision_spam_mean",
        "cv_recall_spam_mean",
        "cv_pr_auc_mean",
        "cv_ham_false_positive_rate_mean",
        "artifact_size_kb",
    ]
    print(cv_df[cols].to_string(index=False))

    # Step 2: Model selection strictly from CV results
    selected_name, selection_reason = select_best_model(cv_df, override_model=override_model)
    spec = CANDIDATE_SPEC_MAP[selected_name]
    print(f"\n[Selection] Winner: {selected_name} — {selection_reason}")

    # Step 3: Tune decision threshold strictly on CV OOF probabilities of the winner
    y_train = train_df["label"].to_numpy(dtype=np.int64)
    selected_threshold, threshold_curve = tune_decision_threshold(
        y_train,
        oof_probs[selected_name],
        max_ham_fpr=max_ham_fpr,
    )
    oof_metrics_default = compute_binary_metrics(y_train, oof_probs[selected_name], threshold=0.5)
    oof_metrics_tuned = compute_binary_metrics(
        y_train, oof_probs[selected_name], threshold=selected_threshold
    )
    print(
        f"[Threshold] CV OOF threshold tuned (max_ham_fpr={max_ham_fpr}): "
        f"0.500 (F1={oof_metrics_default['f1_spam']:.4f}) -> "
        f"{selected_threshold:.3f} (F1={oof_metrics_tuned['f1_spam']:.4f}, "
        f"Ham FPR={oof_metrics_tuned['ham_false_positive_rate']:.4f})"
    )

    # Step 4: Refit winning pipeline on full 80% training split
    final_pipeline = build_candidate_pipeline(selected_name, prep_cfg, random_state=RANDOM_SEED)
    final_pipeline.fit(train_df["message"].tolist(), y_train)

    # Step 5: Evaluate EXACTLY ONCE on untouched 20% holdout test split
    test_messages = test_df["message"].tolist()
    y_test = test_df["label"].to_numpy(dtype=np.int64)
    y_test_prob = np.asarray(final_pipeline.predict_proba(test_messages), dtype=np.float64)[:, 1]

    test_metrics_default = compute_binary_metrics(y_test, y_test_prob, threshold=0.5)
    test_metrics_tuned = compute_binary_metrics(y_test, y_test_prob, threshold=selected_threshold)
    error_analysis = collect_error_analysis(
        test_messages,
        y_test,
        y_test_prob,
        threshold=selected_threshold,
    )
    latency = benchmark_inference_latency(final_pipeline, test_messages[:50])

    print(
        f"\n[Holdout Test — UNTOUCHED ONCE] {selected_name} @ threshold={selected_threshold:.3f}:"
    )
    print(json.dumps(test_metrics_tuned, indent=2))
    print(f"[Latency CPU] median={latency['median_ms']} ms, p95={latency['p95_ms']} ms")

    # Step 6: Export evaluation figures and JSON reports
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    plot_confusion_matrix(
        test_metrics_tuned, selected_name, FIGURES_DIR / "confusion_matrix_final.png"
    )
    plot_pr_roc_curves(y_test, y_test_prob, selected_name, FIGURES_DIR / "pr_roc_curves.png")
    plot_calibration_curve(
        y_test, y_test_prob, selected_name, FIGURES_DIR / "calibration_curve.png"
    )
    plot_threshold_tradeoff(
        threshold_curve, selected_threshold, selected_name, FIGURES_DIR / "threshold_tradeoff.png"
    )

    test_report = {
        "model_version": MODEL_VERSION,
        "selected_model": selected_name,
        "selection_reason": selection_reason,
        "decision_threshold": selected_threshold,
        "cv_oof_metrics_at_default_threshold": oof_metrics_default,
        "cv_oof_metrics_at_tuned_threshold": oof_metrics_tuned,
        "test_metrics_at_default_threshold": test_metrics_default,
        "test_metrics_at_tuned_threshold": test_metrics_tuned,
        "legacy_w2v_rf_leakfree_cv": w2v_row,
        "legacy_v1_reported_metrics": {
            "note": "Original notebook Cell 47 / model_report_v1.png (had pre-split leakage)",
            "accuracy": 0.9597,
            "precision_spam": 0.8770,
            "recall_spam": 0.8045,
            "f1_spam": 0.8392,
            "precision_ham": 0.9710,
            "recall_ham": 0.9831,
            "f1_ham": 0.9770,
            "macro_f1": 0.9081,
            "weighted_f1": 0.9590,
            "confusion_matrix": {"tn": 870, "fp": 15, "fn": 26, "tp": 107},
        },
        "latency_cpu": latency,
        "error_analysis": error_analysis,
    }
    (EVALUATION_DIR / "test_evaluation.json").write_text(
        json.dumps(test_report, indent=2), encoding="utf-8"
    )
    (EVALUATION_DIR / "threshold_curve.json").write_text(
        json.dumps(threshold_curve, indent=2), encoding="utf-8"
    )

    # Step 7: Save self-contained production artifacts
    winner_cv_row = cv_df.loc[cv_df["model"] == selected_name].iloc[0].to_dict()
    metadata: dict[str, Any] = {
        "model_version": MODEL_VERSION,
        "created_at_utc": datetime.now(UTC).isoformat(),
        "selected_model": selected_name,
        "model_family": spec.family,
        "description": spec.description,
        "selection_reason": selection_reason,
        "decision_threshold": selected_threshold,
        "probability_calibrated": spec.probability_calibrated,
        "training_config": {
            "dataset_source": source,
            "dataset_file": dataset_path.name,
            "dataset_sha256": dataset_sha,
            "dataset_license": "CC BY 4.0 (UCI SMS Spam Collection, Almeida et al. 2011)",
            "test_size": TEST_SIZE,
            "cv_folds": CV_FOLDS,
            "random_seed": RANDOM_SEED,
            "max_ham_fpr_constraint": max_ham_fpr,
            "train_rows": int(len(train_df)),
            "test_rows": int(len(test_df)),
            "dataset_validation": validation_report.to_dict(),
        },
        "metrics": {
            "cv_5fold": {k: v for k, v in winner_cv_row.items() if k.startswith("cv_")},
            "cv_oof_tuned": oof_metrics_tuned,
            "holdout_test_tuned": test_metrics_tuned,
            "holdout_test_default_0_5": test_metrics_default,
        },
        "latency_cpu": latency,
    }
    saved = save_artifacts(final_pipeline, metadata, prep_cfg)
    print(f"\n[Artifacts] Saved production bundle: {saved}")

    # Step 8: Smoke-test reloading from disk independently of training dataset
    predictor = SpamShieldPredictor.from_artifacts()
    smoke = predictor.predict("URGENT! Call 08001234567 now to claim your £1000 FREE prize!")
    print(
        f"[Smoke Check] label={smoke.label}, p_spam={smoke.spam_probability}, "
        f"tier={smoke.confidence_tier}, signals={len(smoke.signals)}"
    )
    return metadata


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Train and export SpamShield v2 pipeline.")
    parser.add_argument("--source", choices=("uci", "legacy_csv"), default="uci")
    parser.add_argument("--max-ham-fpr", type=float, default=0.015)
    parser.add_argument("--model", type=str, default=None, help="Optional candidate override.")
    parser.add_argument("--skip-w2v", action="store_true", help="Skip optional Gensim baseline.")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    run_training_pipeline(
        source=args.source,
        max_ham_fpr=args.max_ham_fpr,
        override_model=args.model,
        include_w2v_baseline=not args.skip_w2v,
    )


if __name__ == "__main__":
    main()
