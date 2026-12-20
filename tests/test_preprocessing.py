"""Tests for shared preprocessing, mojibake repair, domain tokens, and structural features."""

from __future__ import annotations

import numpy as np

from spamshield.preprocessing import (
    STRUCTURAL_FEATURE_NAMES,
    StructuralFeatureExtractor,
    TextNormalizer,
    extract_signal_flags,
    normalize_text,
    repair_text_encoding,
)


def test_repair_mojibake_idempotent() -> None:
    corrupted = "Win å£1000 prize! Will Ì_ go?"
    fixed = repair_text_encoding(corrupted)
    assert "£1000" in fixed
    assert "ü" in fixed
    assert repair_text_encoding(fixed) == fixed


def test_domain_token_normalization_preserves_signals() -> None:
    msg = "URGENT! Claim £500 at https://win.example.com or email a@b.co or call 08001234567 (2nd try)!"
    norm = normalize_text(msg)
    assert "urltoken" in norm
    assert "emailtoken" in norm
    assert "moneytoken" in norm
    assert "phonetoken" in norm
    assert norm == norm.lower()


def test_normalize_edge_cases_never_fail() -> None:
    for sample in ("", "   \n\t  ", "12345", "😀🔥🚀", "!!!???$$$", "A" * 10000):
        out = normalize_text(sample, max_chars=5000)
        assert isinstance(out, str)


def test_structural_features_finite_and_bounded() -> None:
    ext = StructuralFeatureExtractor()
    samples = [
        "",
        "   ",
        "Hey are we still meeting at 6?",
        "FREE £1000!! CALL 08001234567 https://spam.biz",
        "🎉🎉🎉",
        "X" * 8000,
    ]
    mat = ext.transform(samples)
    assert mat.shape == (len(samples), len(STRUCTURAL_FEATURE_NAMES))
    assert np.all(np.isfinite(mat))
    assert np.all(mat >= 0.0)


def test_text_normalizer_transformer_matches_function() -> None:
    samples = ["Win £500 now!", "Hello friend, see you soon."]
    transformer = TextNormalizer()
    assert transformer.fit_transform(samples) == [normalize_text(s) for s in samples]


def test_extract_signal_flags_detects_spam_indicators() -> None:
    msg = "URGENT WINNER!! Claim £1000 at www.prize.co.uk or text 85069 NOW!!"
    signals = {item["signal"] for item in extract_signal_flags(msg)}
    assert {
        "url_detected",
        "currency_detected",
        "phone_or_shortcode",
        "excessive_exclamation",
    }.issubset(signals)
