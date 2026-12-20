# SpamShield v2 — Phase 2 ML Redevelopment Report

## 1. Executive Summary

SpamShield's ML foundation has been rebuilt into a modular, reproducible, CPU-only Python package (`src/spamshield/`) with strict leakage prevention, clean UCI dataset ingestion, automated tests (`32 passed`), and Ruff formatting/linting (`0 errors`).

| Metric | Legacy v1 *(reported, with leakage)* | v2 Winner *(untouched holdout test)* | Delta |
| --- | ---: | ---: | ---: |
| **Model** | Word2Vec (100d) + ROS + MinMax + RF | Word+Char TF-IDF + Calibrated LinearSVC | — |
| **Accuracy** | `0.9597` | **`0.9864`** | `+0.0267` |
| **Spam Precision** | `0.8770` | **`0.9911`** | **`+0.1141`** |
| **Spam Recall** | `0.8045` | **`0.8952`** | **`+0.0907`** |
| **Spam F1** | `0.8392` | **`0.9407`** | **`+0.1015`** |
| **Macro F1** | `0.9081` | **`0.9665`** | **`+0.0584`** |
| **Weighted F1** | `0.9590` | **`0.9861`** | `+0.0271` |
| **Ham False Positive Rate** | `0.0169` (`15 / 885`) | **`0.0011`** (`1 / 904`) | **`15× fewer FPs`** |
| **PR-AUC / ROC-AUC** | *Not reported* | **`0.9817` / `0.9928`** | — |
| **Brier Score (Calibration)** | *Not reported* | **`0.0101`** | — |
| **Artifact Size** | `9,737.4 KB` (`9.51 MB`) | **`516.8 KB` (`0.50 MB`)** | **`18.8× smaller`** |
| **Production Runtime Deps** | Streamlit, Gensim, NLTK, SciPy, sklearn | `scikit-learn`, `joblib`, `numpy`, `scipy` | No NLTK/Gensim |

---

## 2. Preserved Legacy Baseline & Compatibility Check

All original v1 files were relocated via `git mv` into `legacy/` with full Git history preserved:
- `legacy/app_v1.py`, `legacy/code_v1.ipynb`, `legacy/model_report_v1.png`, `legacy/requirements_v1.txt`
- `legacy/models/hamvsspamclassifier.pkl` (`3.12 MB`), `legacy/models/hamvsspamword2vec.model` (`6.39 MB`)
- Original dataset retained verbatim at `data/spam.csv`.

**Live Deserialization Verification (`scikit-learn 1.10.0`):**
Attempting to unpickle `legacy/models/hamvsspamclassifier.pkl` (`scikit-learn 1.2.2`) raises `InconsistentVersionWarning` and **hard-crashes** with:
```text
TypeError: sklearn.tree._tree.Tree.__cinit__() takes exactly 4 positional arguments (3 given)
```
This confirms the Phase 1 finding that the v1 artifact cannot be safely deployed on modern Python/scikit-learn stacks without retraining.

---

## 3. Dataset Switch & Hygiene (`data/SMSSpamCollection`)

Switched primary training data from the corrupted Kaggle CSV to the official UTF-8 **UCI SMS Spam Collection** (CC BY 4.0, Almeida et al., 2011), eliminating 50 truncated trailing-column rows and `å£` mojibake.

- **Raw rows:** `5,574`
- **Clean unique normalized rows:** **`5,136`** (`ham = 4,517`, `spam = 619`, imbalance ratio **`7.30:1`**)
- **Deduplication order:** Exact `(message, label)` and normalized-text duplicates removed **strictly before** splitting.
- **Zero-leakage assertion:** Automated check verifies `set(train["normalized"]).isdisjoint(set(test["normalized"]))`.
- **Splits (`random_state=42`, stratified):**
  - Training split: **`4,108`** rows (`495` spam / `3,613` ham)
  - Untouched holdout test split: **`1,028`** rows (`124` spam / `904` ham)

---

## 4. Leak-Free 5-Fold Stratified CV Benchmark (Train Split Only)

Every vectorizer, scaler, SVD projection, and classifier was fit strictly inside each CV fold. The holdout test set was never accessed during model selection or threshold tuning.

| Model | Spam F1 (CV) | Precision (CV) | Recall (CV) | PR-AUC (CV) | Ham FPR (CV) | Artifact KB |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **`tfidf_word_char_linearsvc_cal`** ★ | **`0.9599`** | `0.9771` | `0.9434` | **`0.9843`** | `0.0031` | `516.8` |
| `tfidf_word_char_lr` | `0.9582` | `0.9672` | `0.9495` | `0.9830` | `0.0044` | `313.1` |
| `tfidf_word_linearsvc_cal` | `0.9579` | `0.9729` | `0.9434` | `0.9822` | `0.0036` | `220.5` |
| `tfidf_word_lr` | `0.9571` | `0.9670` | `0.9475` | `0.9805` | `0.0044` | `136.8` |
| `hybrid_lr` | `0.9536` | `0.9729` | `0.9354` | `0.9814` | `0.0036` | `313.3` |
| `hybrid_linearsvc_cal` | `0.9522` | `0.9767` | `0.9293` | `0.9828` | `0.0031` | `503.3` |
| `lsa_rf_dense` *(dense SVD+RF proxy)* | `0.9378` | `0.9663` | `0.9111` | `0.9680` | `0.0044` | `6,773.5` |
| `hybrid_cnb` | `0.9339` | `0.9152` | **`0.9535`** | `0.9779` | `0.0122` | `712.1` |
| `tfidf_word_mnb` | `0.9170` | **`0.9954`** | `0.8505` | `0.9715` | **`0.0006`** | `222.1` |
| `tfidf_word_cnb` | `0.9159` | `0.8906` | `0.9434` | `0.9715` | `0.0160` | `278.3` |

*(Optional `gensim` Word2Vec leak-free live CV run was skipped because `gensim` is not installed in the lean Python 3.12 `.venv`; `lsa_rf_dense` provides a deterministic pure-scikit-learn dense-embedding + Random Forest comparison, trailing the sparse linear winner by `-0.0221` Spam F1 while costing `13×` more disk space.)*

### Key Ablation Insights
1. **Character n-grams (`char_wb`, 3–5) help:** Improved `LinearSVC` CV Spam F1 (`0.9579 → 0.9599`) and PR-AUC (`0.9822 → 0.9843`) by capturing SMS abbreviations, typos, and obfuscated tokens.
2. **Domain tokens beat extra dense structural columns:** Adding `MaxAbsScaler` structural features slightly *lowered* linear Spam F1 (`0.9599 → 0.9522` for LinearSVC, `0.9582 → 0.9536` for LR) because `urltoken`, `moneytoken`, `emailtoken`, and `phonetoken` already represent those signals inside L2-normalized TF-IDF space. Structural indicators remain exposed as human-readable explanation flags at inference time.
3. **Sigmoid calibration works cleanly:** `CalibratedClassifierCV(LinearSVC, method="sigmoid", cv=3)` achieved Brier score **`0.0080`** on CV and **`0.0101`** on the untouched test split.

---

## 5. Threshold Tuning & Final Holdout Test Evaluation

- **Threshold tuned strictly on CV OOF probabilities (`max_ham_fpr <= 0.015`):**
  - Default `0.500`: CV OOF Spam F1 = `0.9599`, Ham FPR = `0.0030`
  - Selected **`0.420`**: CV OOF Spam F1 = **`0.9642`**, Ham FPR = **`0.0030`**
- **Holdout Test (evaluated ONCE, `n = 1,028`, `124` spam / `904` ham):**
  - Confusion matrix: **`TN = 903`, `FP = 1`, `FN = 13`, `TP = 111`**
  - CPU latency (Intel i5 3rd Gen, 200 single-message runs): **median `5.78 ms`**, **p95 `6.93 ms`**.
  - Plots exported under `docs/figures/`:
    - `model_comparison_cv.png`
    - `confusion_matrix_final.png`
    - `pr_roc_curves.png`
    - `calibration_curve.png`
    - `threshold_tradeoff.png`

### Error Analysis Summary (`docs/evaluation/test_evaluation.json`)
- **Only 1 False Positive (0.11% of ham):** `"Your bill at 3 is £33.65 so thats not bad!"` (`p_spam = 0.6592` — carrier billing mention + currency amount).
- **13 False Negatives (10.5% of spam):** Primarily conversational/borderline messages, jokes/complaints in the UCI corpus (`p_spam = 0.0025–0.0311`), brand promotions (`Burger King...`), a truncated fragment (`"2/2 146tf150p"` at `0.4194`, missing threshold by `0.0006`), and friend-impersonation phishing (`"Oh my god! I've found your number again! ... std ntwk chg £1.50"`).

---

## 6. Production Artifacts & Integrity

Saved atomically under `artifacts/` with SHA-256 verification:
- `artifacts/spamshield_pipeline.joblib` — **`516.82 KB`** (`sha256: eeef743cc69a596a8e3204bbf2972aab9584411296b80d1ae4cbc62de4e28f67`)
- `artifacts/model_metadata.json` — model version `2.0.0`, selection rationale, threshold, CV/test metrics, dependency versions (`python 3.12.10`, `scikit-learn 1.10.0`, `numpy 2.5.5`, `scipy 1.18.1`, `joblib 1.6.0`), dataset SHA-256
- `artifacts/preprocessing_config.json` — serialized shared preprocessing parameters

Inference (`SpamShieldPredictor.from_artifacts()`) loads cleanly **without touching `data/`** or downloading any external resources.

---

## 7. Kaggle GPU Strategy Decision

**No Kaggle notebook was created — GPU compute is unnecessary for SpamShield v2.**
- The entire 10-model, 5-fold CV benchmark, final fit, threshold tuning, artifact export, and 5 diagnostic plots executed in **`1m 34s` on the local Intel i5 3rd-Gen CPU**.
- Production deployment targets **Render Free (`512 MB RAM`, `0.1 vCPU`, no GPU)**, where a 250–500 MB transformer cannot fit cleanly.
- If you later want a purely *offline research ablation* comparing a fine-tuned DistilBERT/MiniLM ceiling against this `0.50 MB` classical model, that optional Kaggle T4 notebook can be added separately without blocking Phase 3.

---

## 8. Quality Verification

- `pytest`: **32 / 32 passed** in `5.83s` (data loading/validation/leakage, preprocessing/mojibake/domain tokens/structural features, serialization round-trip/checksum tampering/production bundle verification, and inference edge cases including empty, whitespace, non-string, numbers, URLs, emojis, punctuation, mixed case, OOV gibberish, mojibake, and >5,000-char truncation).
- `ruff check src tests`: **All checks passed**.
- `ruff format --check src tests`: **19 files already formatted**.
- **Note for Phase 3:** `LogisticRegression` in `candidates.py` emits a `FutureWarning` in `scikit-learn 1.10.0` (`C` deprecated in favor of `alpha`, to be removed in `1.14`); kept as `C=` for compatibility with `scikit-learn 1.5–1.13`. Zero warnings occur during production inference.
