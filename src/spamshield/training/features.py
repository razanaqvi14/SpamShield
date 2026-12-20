"""Reusable scikit-learn feature extraction pipelines shared across candidates."""

from __future__ import annotations

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import MaxAbsScaler

from spamshield.config import PreprocessingConfig
from spamshield.preprocessing import StructuralFeatureExtractor, TextNormalizer


def build_word_tfidf_branch(
    prep_cfg: PreprocessingConfig,
    *,
    max_features: int = 8000,
    ngram_range: tuple[int, int] = (1, 2),
    min_df: int = 2,
) -> Pipeline:
    """Normalized word n-gram TF-IDF branch."""
    return Pipeline(
        steps=[
            (
                "normalize",
                TextNormalizer(
                    repair_mojibake=prep_cfg.repair_mojibake,
                    unescape_html=prep_cfg.unescape_html,
                    replace_entities=prep_cfg.replace_entities,
                    lowercase=prep_cfg.lowercase,
                    max_chars=prep_cfg.max_chars,
                ),
            ),
            (
                "tfidf",
                TfidfVectorizer(
                    ngram_range=ngram_range,
                    max_features=max_features,
                    min_df=min_df,
                    sublinear_tf=True,
                    token_pattern=r"(?u)\b[a-zA-Z0-9_]{2,}\b",
                ),
            ),
        ]
    )


def build_char_tfidf_branch(
    prep_cfg: PreprocessingConfig,
    *,
    max_features: int = 12000,
    ngram_range: tuple[int, int] = (3, 5),
    min_df: int = 3,
) -> Pipeline:
    """Character n-gram (char_wb) branch capturing obfuscation, slang, and typos."""
    return Pipeline(
        steps=[
            (
                "normalize",
                TextNormalizer(
                    repair_mojibake=prep_cfg.repair_mojibake,
                    unescape_html=prep_cfg.unescape_html,
                    replace_entities=prep_cfg.replace_entities,
                    lowercase=prep_cfg.lowercase,
                    max_chars=prep_cfg.max_chars,
                ),
            ),
            (
                "tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=ngram_range,
                    max_features=max_features,
                    min_df=min_df,
                    sublinear_tf=True,
                ),
            ),
        ]
    )


def build_structural_branch(prep_cfg: PreprocessingConfig) -> Pipeline:
    """Non-negative, MaxAbs-scaled structural SMS features (length, digits, URL, currency)."""
    return Pipeline(
        steps=[
            (
                "extract",
                StructuralFeatureExtractor(
                    repair_mojibake=prep_cfg.repair_mojibake,
                    unescape_html=prep_cfg.unescape_html,
                    max_chars=prep_cfg.max_chars,
                ),
            ),
            ("scale", MaxAbsScaler()),
        ]
    )


def build_feature_block(kind: str, prep_cfg: PreprocessingConfig) -> FeatureUnion:
    """Construct a named FeatureUnion so explanations can inspect branch prefixes."""
    if kind == "word":
        return FeatureUnion([("word", build_word_tfidf_branch(prep_cfg))])
    if kind == "word_char":
        return FeatureUnion(
            [
                ("word", build_word_tfidf_branch(prep_cfg)),
                ("char", build_char_tfidf_branch(prep_cfg)),
            ]
        )
    if kind == "hybrid":
        return FeatureUnion(
            [
                ("word", build_word_tfidf_branch(prep_cfg)),
                ("char", build_char_tfidf_branch(prep_cfg)),
                ("struct", build_structural_branch(prep_cfg)),
            ]
        )
    raise ValueError(f"Unknown feature block kind: {kind!r}")
