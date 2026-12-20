"""Candidate ML pipeline definitions for systematic leak-free benchmarking."""

from __future__ import annotations

from dataclasses import dataclass

from sklearn.calibration import CalibratedClassifierCV
from sklearn.decomposition import TruncatedSVD
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB, MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from spamshield.config import RANDOM_SEED, PreprocessingConfig
from spamshield.training.features import build_feature_block


@dataclass(frozen=True)
class CandidateSpec:
    """Metadata describing a candidate classification pipeline."""

    name: str
    family: str
    feature_kind: str
    description: str
    probability_calibrated: bool


CANDIDATE_SPECS: tuple[CandidateSpec, ...] = (
    CandidateSpec(
        name="tfidf_word_mnb",
        family="naive_bayes",
        feature_kind="word",
        description="Word TF-IDF (1-2g) + MultinomialNB(alpha=0.5)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="tfidf_word_cnb",
        family="naive_bayes",
        feature_kind="word",
        description="Word TF-IDF (1-2g) + ComplementNB(alpha=0.5)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="tfidf_word_lr",
        family="linear",
        feature_kind="word",
        description="Word TF-IDF (1-2g) + LogisticRegression(C=3.0, balanced)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="tfidf_word_linearsvc_cal",
        family="svm",
        feature_kind="word",
        description="Word TF-IDF (1-2g) + Calibrated LinearSVC(C=0.5, balanced)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="tfidf_word_char_lr",
        family="linear",
        feature_kind="word_char",
        description="Word (1-2g) + Char_wb (3-5g) TF-IDF + LogisticRegression(C=2.0, balanced)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="tfidf_word_char_linearsvc_cal",
        family="svm",
        feature_kind="word_char",
        description="Word (1-2g) + Char_wb (3-5g) TF-IDF + Calibrated LinearSVC(C=0.5, balanced)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="hybrid_cnb",
        family="naive_bayes",
        feature_kind="hybrid",
        description="Word + Char_wb TF-IDF + Structural features + ComplementNB(alpha=0.5)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="hybrid_lr",
        family="linear",
        feature_kind="hybrid",
        description="Word + Char_wb TF-IDF + Structural features + LogisticRegression(C=2.0, balanced)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="hybrid_linearsvc_cal",
        family="svm",
        feature_kind="hybrid",
        description="Word + Char_wb TF-IDF + Structural features + Calibrated LinearSVC(C=0.5, balanced)",
        probability_calibrated=True,
    ),
    CandidateSpec(
        name="lsa_rf_dense",
        family="tree_dense",
        feature_kind="word",
        description="Word TF-IDF + TruncatedSVD(100) + RandomForestClassifier(balanced) [dense proxy for W2V+RF]",
        probability_calibrated=True,
    ),
)

CANDIDATE_SPEC_MAP: dict[str, CandidateSpec] = {spec.name: spec for spec in CANDIDATE_SPECS}


def build_candidate_pipeline(
    name: str,
    prep_cfg: PreprocessingConfig,
    *,
    random_state: int = RANDOM_SEED,
) -> Pipeline:
    """Build a fresh, unfitted sklearn Pipeline for the named candidate."""
    if name not in CANDIDATE_SPEC_MAP:
        raise ValueError(f"Unknown candidate {name!r}. Valid options: {list(CANDIDATE_SPEC_MAP)}")

    spec = CANDIDATE_SPEC_MAP[name]
    features = build_feature_block(spec.feature_kind, prep_cfg)

    if name == "tfidf_word_mnb":
        return Pipeline([("features", features), ("classifier", MultinomialNB(alpha=0.5))])

    if name in ("tfidf_word_cnb", "hybrid_cnb"):
        return Pipeline([("features", features), ("classifier", ComplementNB(alpha=0.5))])

    if name == "tfidf_word_lr":
        clf = LogisticRegression(
            C=3.0, class_weight="balanced", max_iter=1000, random_state=random_state
        )
        return Pipeline([("features", features), ("classifier", clf)])

    if name in ("tfidf_word_char_lr", "hybrid_lr"):
        clf = LogisticRegression(
            C=2.0, class_weight="balanced", max_iter=1000, random_state=random_state
        )
        return Pipeline([("features", features), ("classifier", clf)])

    if name in (
        "tfidf_word_linearsvc_cal",
        "tfidf_word_char_linearsvc_cal",
        "hybrid_linearsvc_cal",
    ):
        base_svc = LinearSVC(C=0.5, class_weight="balanced", random_state=random_state)
        clf = CalibratedClassifierCV(estimator=base_svc, method="sigmoid", cv=3)
        return Pipeline([("features", features), ("classifier", clf)])

    if name == "lsa_rf_dense":
        return Pipeline(
            [
                ("features", features),
                ("svd", TruncatedSVD(n_components=100, random_state=random_state)),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=200,
                        class_weight="balanced",
                        n_jobs=-1,
                        random_state=random_state,
                    ),
                ),
            ]
        )

    raise ValueError(f"Unhandled candidate name: {name!r}")
