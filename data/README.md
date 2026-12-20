# Datasets

## Primary Dataset (Phase 2+): `SMSSpamCollection`
- **Source:** [UCI Machine Learning Repository — SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection)
- **Authors:** Tiago A. Almeida, José María Gómez Hidalgo, Akebo Yamakami (2011)
- **License:** **CC BY 4.0** (Creative Commons Attribution 4.0 International)
- **Format:** UTF-8 tab-separated (`label\tmessage`), 5,574 raw rows, zero truncated trailing columns, no mojibake corruption.
- **Why switched from `spam.csv`:** The Kaggle-reformatted `spam.csv` had 50 truncated rows split across empty trailing columns (`""`, `""`, `""`) due to unescaped quotes, and `å£` mojibake across all 257 rows containing `£`.

## Preserved Legacy Dataset: `spam.csv`
- Original Kaggle CSV retained verbatim strictly for historical comparison and reproducing v1 baseline statistics.

## Citation
> Almeida, T. A., Gómez Hidalgo, J. M., & Yamakami, A. (2011). *Contributions to the study of SMS spam filtering: new collection and results.* Proceedings of the 2011 ACM Symposium on Document Engineering (DocEng '11).
