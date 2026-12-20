# SpamShield v2 Model Card

## Model Summary
- **Model ID:** `tfidf_word_char_linearsvc_cal`
- **Version:** `2.0.0`
- **Architecture:** `FeatureUnion(word TF-IDF (1–2g, 8k), char_wb TF-IDF (3–5g, 12k)) → CalibratedClassifierCV(LinearSVC(C=0.5, class_weight="balanced"), method="sigmoid", cv=3)`
- **Decision Threshold:** `0.420` (tuned strictly on training CV out-of-fold probabilities with constraint `ham_false_positive_rate <= 0.015`)
- **Artifact:** `artifacts/spamshield_pipeline.joblib` (`516.82 KB`, SHA-256 prefix `eeef743cc69a596a`)
- **Calibration:** True calibrated probabilities via Platt scaling (`Brier = 0.0101` on untouched test split).

## Training & Evaluation Data
- **Dataset:** UCI SMS Spam Collection (`data/SMSSpamCollection`, UTF-8, CC BY 4.0) — Almeida, Gómez Hidalgo & Yamakami (2011).
- **Hygiene:** `5,574` raw rows → `5,136` clean unique normalized rows (`4,517` ham / `619` spam, `7.3:1` imbalance).
- **Split:** Stratified 80/20 (`4,108` train / `1,028` holdout test, `random_state=42`) with automated zero-overlap assertion on normalized text.

## Verified Holdout Test Metrics (`n = 1,028`, untouched once)
| Metric | Value | Notes |
| --- | ---: | --- |
| Accuracy | `0.9864` | `1,014 / 1,028` |
| Spam Precision | `0.9911` | `111 / 112` (1 false alarm in 904 ham) |
| Spam Recall | `0.8952` | `111 / 124` caught |
| Spam F1 | `0.9407` | Primary imbalanced metric |
| Ham Precision / Recall / F1 | `0.9858 / 0.9989 / 0.9923` | `903 / 904` ham preserved |
| Macro F1 / Weighted F1 | `0.9665 / 0.9861` | — |
| PR-AUC / ROC-AUC | `0.9817 / 0.9928` | — |
| Brier Score | `0.0101` | Well-calibrated probabilities |
| Confusion Matrix | `TN=903, FP=1, FN=13, TP=111` | Ham FPR `0.11%` |

## Serving

- CPU-only; loaded once per process and warmed with one throwaway prediction.
- Model-only latency: `5.78 ms` median / `6.93 ms` p95 (200 runs, i5 3rd gen). A full API prediction including word-level explanations measured about 9 ms on the same machine.
- Explanations are linear contributions of word features only; character n-grams contribute to the score but are not shown.

## Known Limitations
- Historical UK English SMS corpus (~2004–2011); modern phishing (RCS, crypto/OTP scams, non-English messages) may show domain drift.
- Holdout false positive (`1`): legitimate carrier billing message mentioning `£33.65`.
- Holdout false negatives (`13`): jokes/riddles, conversational/borderline spam, truncated fragment (`"2/2 146tf150p"` at `0.4194`), and friend-impersonation phishing.
- Legitimate automated messages (appointment reminders, delivery notices, OTPs) share surface features with 2011-era spam and can be flagged; the site's "Appointment reminder" example is flagged at `0.987`.
- English only; inputs are truncated to 5,000 characters.
- User feedback collected in production is unverified and is not used for evaluation or retraining.
- Not a standalone security gateway or malware scanner.

For full 10-model CV comparison and ablation analysis, see [phase2_ml_report.md](phase2_ml_report.md).
