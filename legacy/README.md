# Legacy v1 Implementation (Preserved Baseline)

This directory preserves the original SpamShield v1 prototype and its serialized artifacts intact with full Git history (`git mv`).

| File | Original Path | Notes |
| --- | --- | --- |
| `app_v1.py` | `app.py` | Original Streamlit UI (Word2Vec + Random Forest). |
| `code_v1.ipynb` | `code.ipynb` | Original 53-cell Colab training notebook. |
| `model_report_v1.png` | `model's report.png` | Original classification report & confusion matrix screenshot. |
| `requirements_v1.txt` | `requirements.txt` | Original pinned runtime (`scikit-learn==1.2.2`, `gensim==4.3.2`, `nltk==3.8.1`). |
| `models/hamvsspamclassifier.pkl` | `models/hamvsspamclassifier.pkl` | `scikit-learn 1.2.2` `Pipeline(MinMaxScaler, RandomForestClassifier)` (3.12 MB). |
| `models/hamvsspamword2vec.model` | `models/hamvsspamword2vec.model` | Gensim `Word2Vec` (100-dim, 8,038 tokens, 6.39 MB). |

## Verified Original Reported Baseline (`model_report_v1.png` / Cell 47)

- Test support: `1,018` (885 ham, 133 spam — note: **pre-split feature/embedding leakage present** in v1)
- Accuracy: `0.9597` (`977 / 1,018`)
- Ham — Precision: `0.9710`, Recall: `0.9831`, F1: `0.9770`
- Spam — Precision: `0.8770`, Recall: `0.8045`, F1: `0.8392`
- Macro F1: `0.9081`, Weighted F1: `0.9590`
- Confusion matrix: `TN=870, FP=15, FN=26, TP=107`

## Reproducing the v1 Architecture Without Leakage

See `src/spamshield/training/benchmark.py` for the leak-free reproduction of the v1 Word2Vec + RandomOverSampler + RandomForest baseline (optional `legacy` extras: `gensim`, `nltk`) and a pure-NumPy/scikit-learn comparison benchmark. Note that `hamvsspamclassifier.pkl` was pickled under `scikit-learn==1.2.2`, so loading it directly requires an isolated legacy environment with `scikit-learn==1.2.2` and `gensim==4.3.2`.
