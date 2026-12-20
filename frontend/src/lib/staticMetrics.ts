import modelMetadataRaw from "@/data/model_metadata.json";
import cvResultsRaw from "@/data/cv_results.json";
import testEvaluationRaw from "@/data/test_evaluation.json";
import thresholdCurveRaw from "@/data/threshold_curve.json";
import type {
  BinaryMetrics,
  CvLeaderboardRow,
  LegacyMetrics,
  ModelInfoResponse,
  ThresholdPoint,
} from "./types";

/**
 * Build-time snapshot of the Phase 2 evaluation artifacts.
 *
 * Every metric shown on the site comes from these files, which are byte-for-byte copies of
 * `artifacts/model_metadata.json` and `docs/evaluation/*.json` (enforced by
 * `src/lib/__tests__/dataIntegrity.test.ts`). Rendering from a bundled snapshot means the
 * model card works instantly and even when the free-tier API is asleep.
 */

export interface ErrorExample {
  message: string;
  spam_probability: number;
}

export interface ModelSnapshot extends ModelInfoResponse {
  thresholdCurve: ThresholdPoint[];
  falseNegatives: ErrorExample[];
  falsePositives: ErrorExample[];
}

export function getStaticModelInfo(): ModelSnapshot {
  const meta = modelMetadataRaw;
  return {
    model_version: meta.model_version,
    selected_model: meta.selected_model,
    model_family: meta.model_family,
    description: meta.description,
    selection_reason: meta.selection_reason,
    decision_threshold: meta.decision_threshold,
    probability_calibrated: meta.probability_calibrated,
    created_at_utc: meta.created_at_utc,
    artifact: {
      filename: meta.artifact.filename,
      size_kb: meta.artifact.size_kb,
      sha256_prefix: meta.artifact.sha256.slice(0, 16),
    },
    training_config: meta.training_config,
    metrics: {
      cv_oof_tuned: meta.metrics.cv_oof_tuned as BinaryMetrics,
      holdout_test_tuned: meta.metrics.holdout_test_tuned as BinaryMetrics,
      holdout_test_default_0_5: meta.metrics.holdout_test_default_0_5 as BinaryMetrics,
    },
    latency_cpu: meta.latency_cpu,
    dependencies: meta.dependencies,
    cv_leaderboard: cvResultsRaw as CvLeaderboardRow[],
    legacy_v1_reported_metrics: testEvaluationRaw.legacy_v1_reported_metrics as LegacyMetrics,
    error_analysis_counts: {
      false_positive_count: testEvaluationRaw.error_analysis.false_positive_count,
      false_negative_count: testEvaluationRaw.error_analysis.false_negative_count,
    },
    thresholdCurve: thresholdCurveRaw as ThresholdPoint[],
    falseNegatives: testEvaluationRaw.error_analysis.false_negatives as ErrorExample[],
    falsePositives: testEvaluationRaw.error_analysis.false_positives as ErrorExample[],
  };
}

/** Singleton snapshot used by server-rendered sections. */
export const MODEL = getStaticModelInfo();
