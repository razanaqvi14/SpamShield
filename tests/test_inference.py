"""Tests for production CPU inference, edge cases, and calibrated probability contracts."""

from __future__ import annotations

import math

import pytest

from spamshield.inference import InvalidInputError, SpamShieldPredictor


@pytest.fixture(scope="module")
def predictor() -> SpamShieldPredictor:
    return SpamShieldPredictor.from_artifacts()


def test_clear_spam_and_ham_predictions(predictor: SpamShieldPredictor) -> None:
    spam_res = predictor.predict(
        "WINNER!! As a valued network customer you have been selected to receive a £900 prize reward! "
        "To claim call 09061701461. Claim code KL341. Valid 12 hours only."
    )
    ham_res = predictor.predict("Hey, are we still grabbing lunch at 1pm tomorrow? Let me know.")

    assert spam_res.is_spam is True
    assert spam_res.label == "spam"
    assert spam_res.spam_probability >= 0.70

    assert ham_res.is_spam is False
    assert ham_res.label == "ham"
    assert ham_res.spam_probability <= 0.30


@pytest.mark.parametrize("bad_input", ["", "   ", "\n\t  \r"])
def test_empty_or_whitespace_rejected(predictor: SpamShieldPredictor, bad_input: str) -> None:
    with pytest.raises(InvalidInputError):
        predictor.predict(bad_input)


def test_non_string_rejected(predictor: SpamShieldPredictor) -> None:
    with pytest.raises(InvalidInputError):
        predictor.predict(None)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "edge_text",
    [
        "ok",
        "k",
        "1234567890",
        "https://example.com/offer?id=123",
        "😀🔥💰🚀🎉",
        "!!!???$$$***@@@###",
        "HeLLo WoRLd FrEe WiN tExT",
        "xzqjvkmplw qwrtyplmnb zxcvbnm",  # completely unknown vocabulary
        "word " * 1500,  # excessively long message (> MAX_INPUT_CHARS)
        "Win å£500 prize!! Reply STOP to 82277",  # mojibake input
    ],
)
def test_edge_cases_produce_finite_valid_output(
    predictor: SpamShieldPredictor,
    edge_text: str,
) -> None:
    res = predictor.predict(edge_text)
    assert res.label in ("ham", "spam")
    assert math.isfinite(res.spam_probability)
    assert math.isfinite(res.ham_probability)
    assert 0.0 <= res.spam_probability <= 1.0
    assert 0.0 <= res.ham_probability <= 1.0
    assert abs((res.spam_probability + res.ham_probability) - 1.0) < 1e-4
    assert res.probability_calibrated is True


def test_long_message_sets_truncated_flag(predictor: SpamShieldPredictor) -> None:
    long_msg = "Hello friend! " * 600
    res = predictor.predict(long_msg)
    assert res.truncated is True
    assert res.original_char_count == len(long_msg)


def test_batch_prediction_preserves_order(predictor: SpamShieldPredictor) -> None:
    msgs = [
        "See you at the office in 10 minutes.",
        "URGENT! FREE entry to win £1000 cash. Text WIN to 88888 now!",
    ]
    results = predictor.predict_batch(msgs)
    assert len(results) == 2
    assert results[0].is_spam is False
    assert results[1].is_spam is True


def test_top_terms_explain_prediction(predictor: SpamShieldPredictor) -> None:
    """Regression: word-level attributions must be populated (previously always empty)."""
    spam_res = predictor.predict("You have WON a £500 voucher! Call 09061701461 to claim now.")
    assert spam_res.top_terms, "expected non-empty word-level attributions"
    for term in spam_res.top_terms:
        assert term["direction"] in {"spam", "ham"}
        assert math.isfinite(term["weight"])
        assert not term["feature"].startswith("char__")
    # The strongest contributor of a clear spam message should push towards spam.
    assert spam_res.top_terms[0]["direction"] == "spam"

    ham_res = predictor.predict("Are you still coming over for dinner tonight?")
    assert ham_res.top_terms
    assert any(term["direction"] == "ham" for term in ham_res.top_terms)


def test_pipeline_feature_names_resolve(predictor: SpamShieldPredictor) -> None:
    features = predictor.pipeline.named_steps["features"]
    names = features.get_feature_names_out()
    assert len(names) > 1000
    assert any(str(n).startswith("word__") for n in names)
    assert any(str(n).startswith("char__") for n in names)
