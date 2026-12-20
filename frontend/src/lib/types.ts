export type LabelLiteral = "ham" | "spam";
export type ConfidenceTier = "high" | "medium" | "low";

export interface SignalFlag {
  signal: string;
  label: string;
}

export interface TermAttribution {
  feature: string;
  direction: LabelLiteral;
  weight: number;
}

export interface PredictResponse {
  prediction_id: string | null;
  logged: boolean;
  label: LabelLiteral;
  display_label: "SPAM" | "NOT SPAM";
  is_spam: boolean;
  spam_probability: number | null;
  ham_probability: number | null;
  threshold: number;
  confidence_tier: ConfidenceTier;
  probability_calibrated: boolean;
  processing_time_ms: number;
  message_length: number;
  truncated: boolean;
  model_name: string;
  model_version: string;
  signals: SignalFlag[];
  top_terms: TermAttribution[];
}

export interface FeedbackResponse {
  feedback_id: string;
  prediction_id: string;
  corrected_label: LabelLiteral;
  agrees_with_prediction: boolean;
  created_at: string;
  message: string;
}

export interface FeedbackStats {
  total_submitted: number;
  agreed_count: number;
  disagreed_count: number;
  user_agreement_rate: number | null;
}

export interface ModelUsageEntry {
  model_version: string;
  model_name: string;
  prediction_count: number;
}

export interface StatsResponse {
  total_predictions: number;
  spam_predictions: number;
  ham_predictions: number;
  avg_processing_time_ms: number;
  avg_message_length: number;
  feedback: FeedbackStats;
  models: ModelUsageEntry[];
  data_disclaimer: string;
}

export interface HealthResponse {
  status: "ok" | "degraded" | "unavailable";
  service: string;
  version: string;
  model: {
    loaded: boolean;
    model_name?: string;
    model_version?: string;
    error?: string;
  };
  database: {
    configured: boolean;
    checked: boolean;
    reachable?: boolean;
    latency_ms?: number | null;
    error?: string | null;
  };
}

export interface ConfusionMatrixCounts {
  tn: number;
  fp: number;
  fn: number;
  tp: number;
}

export interface BinaryMetrics {
  threshold: number;
  support_total: number;
  support_ham: number;
  support_spam: number;
  accuracy: number;
  precision_spam: number;
  recall_spam: number;
  f1_spam: number;
  precision_ham: number;
  recall_ham: number;
  f1_ham: number;
  macro_f1: number;
  weighted_f1: number;
  roc_auc: number;
  pr_auc: number;
  brier_score: number;
  ham_false_positive_rate: number;
  confusion_matrix: ConfusionMatrixCounts;
}

export interface CvLeaderboardRow {
  model: string;
  family: string;
  description: string;
  artifact_size_kb: number;
  cv_fit_seconds: number;
  cv_f1_spam_mean: number;
  cv_f1_spam_std: number;
  cv_precision_spam_mean: number;
  cv_recall_spam_mean: number;
  cv_pr_auc_mean: number;
  cv_roc_auc_mean: number;
  cv_brier_score_mean: number;
  cv_ham_false_positive_rate_mean: number;
}

export interface LegacyMetrics {
  note: string;
  accuracy: number;
  precision_spam: number;
  recall_spam: number;
  f1_spam: number;
  precision_ham: number;
  recall_ham: number;
  f1_ham: number;
  macro_f1: number;
  weighted_f1: number;
  confusion_matrix: ConfusionMatrixCounts;
}

export interface ModelInfoResponse {
  model_version: string;
  selected_model: string;
  model_family: string;
  description: string;
  selection_reason: string;
  decision_threshold: number;
  probability_calibrated: boolean;
  created_at_utc: string;
  artifact: {
    filename: string;
    size_kb: number;
    sha256_prefix: string;
  };
  training_config: {
    dataset_source: string;
    dataset_file: string;
    dataset_sha256: string;
    dataset_license: string;
    test_size: number;
    cv_folds: number;
    random_seed: number;
    max_ham_fpr_constraint: number;
    train_rows: number;
    test_rows: number;
    dataset_validation: {
      raw_rows: number;
      clean_rows: number;
      ham_count: number;
      spam_count: number;
      spam_ratio: number;
      imbalance_ratio_ham_to_spam: number;
      exact_duplicate_rows: number;
      normalized_duplicate_rows: number;
    };
  };
  metrics: {
    cv_oof_tuned: BinaryMetrics;
    holdout_test_tuned: BinaryMetrics;
    holdout_test_default_0_5: BinaryMetrics;
  };
  latency_cpu: {
    median_ms: number;
    p95_ms: number;
    mean_ms: number;
    runs: number;
  };
  dependencies: Record<string, string>;
  cv_leaderboard: CvLeaderboardRow[];
  legacy_v1_reported_metrics: LegacyMetrics | null;
  error_analysis_counts: {
    false_positive_count: number;
    false_negative_count: number;
  } | null;
}

/** One row of docs/evaluation/threshold_curve.json (CV out-of-fold, training split only). */
export interface ThresholdPoint {
  threshold: number;
  precision_spam: number;
  recall_spam: number;
  f1_spam: number;
  ham_fpr: number;
}

/** Error body returned by every FastAPI error handler. */
export interface ApiErrorBody {
  detail: string;
  error_code?: string;
}
