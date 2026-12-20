"""Shared text cleaning, domain-token normalization, and structural feature extraction.

This module is the single source of truth used identically during both model
training and production inference.
"""

from __future__ import annotations

import html
import math
import re
from collections.abc import Iterable, Sequence
from typing import Any

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin

from spamshield.config import MAX_INPUT_CHARS

# Classic Kaggle SMS Spam Collection mojibake replacements (safe & idempotent on clean UTF-8)
_MOJIBAKE_MAP: tuple[tuple[str, str], ...] = (
    ("\u00e5\u00a3", "£"),  # å£ -> £
    ("\u00c2\u00a3", "£"),  # Â£ -> £
    ("\u00cc_", "ü"),  # Ì_ -> ü (classic SMS corpus artifact)
    ("\u00cc\u0089", "'"),
    ("\u00e2\u0080\u0099", "'"),
    ("\u00e2\u0080\u009c", '"'),
    ("\u00e2\u0080\u009d", '"'),
    ("\u00e2\u0080\u0093", "-"),
    ("\u00e2\u0080\u0094", "-"),
    ("\u00e2\u0080\u00a6", "..."),
)

# Compiled entity/signal regexes
_URL_RE = re.compile(
    r"(?:https?://\S+|www\.\S+|\b[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.(?:com|co\.uk|uk|net|org|biz|info|io|me|ly|tv|mob)\b(?:/\S*)?)",
    re.IGNORECASE,
)
_EMAIL_RE = re.compile(r"\b[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}\b", re.IGNORECASE)
_CURRENCY_SYMBOL_RE = re.compile(r"[\$£€]")
_MONEY_RE = re.compile(
    r"(?:[\$£€]\s?\d+(?:[.,]\d{1,2})?|\b\d+(?:[.,]\d{1,2})?\s?(?:p|ppm|ppw|pence|pound|pounds|usd|eur|gbp)\b)",
    re.IGNORECASE,
)
# UK/international phone numbers, premium shortcodes (5-12 digits), or spaced phone numbers
_PHONE_RE = re.compile(r"(?:\+?\d[\d\s\-()]{6,}\d|\b\d{5,12}\b)")
_NUMBER_RE = re.compile(r"\b\d+(?:[.,]\d+)?\b")
_CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\u200b-\u200f\ufeff]")
_HTML_PLACEHOLDER_RE = re.compile(r"<#>")
_WHITESPACE_RE = re.compile(r"\s+")

STRUCTURAL_FEATURE_NAMES: tuple[str, ...] = (
    "char_len_log",
    "word_count_log",
    "digit_ratio",
    "upper_ratio",
    "excl_count_log",
    "quest_count_log",
    "has_url",
    "has_email",
    "has_currency",
    "has_phone_or_shortcode",
)


def repair_text_encoding(text: str) -> str:
    """Fix common Latin-1 / Windows-1252 mojibake sequences idempotently."""
    for bad, good in _MOJIBAKE_MAP:
        if bad in text:
            text = text.replace(bad, good)
    return text


def preclean_raw_text(
    text: str,
    *,
    repair_mojibake: bool = True,
    unescape_html: bool = True,
    max_chars: int = MAX_INPUT_CHARS,
) -> str:
    """Repair encoding, unescape HTML entities, strip control chars, and bound length."""
    if not isinstance(text, str):
        raise TypeError(f"Expected str input, got {type(text).__name__}")
    cleaned = text[:max_chars]
    cleaned = _CONTROL_CHARS_RE.sub(" ", cleaned)
    if repair_mojibake:
        cleaned = repair_text_encoding(cleaned)
    if unescape_html:
        cleaned = html.unescape(cleaned)
        cleaned = _HTML_PLACEHOLDER_RE.sub(" <NUM> ", cleaned)
    return cleaned.strip()


def normalize_text(
    text: str,
    *,
    repair_mojibake: bool = True,
    unescape_html: bool = True,
    replace_entities: bool = True,
    lowercase: bool = True,
    max_chars: int = MAX_INPUT_CHARS,
) -> str:
    """Normalize a single message into canonical tokens for vectorization.

    Preserves high-value spam indicators as compact domain tokens instead of
    stripping URLs, currency amounts, and phone/shortcodes outright.
    """
    cleaned = preclean_raw_text(
        text,
        repair_mojibake=repair_mojibake,
        unescape_html=unescape_html,
        max_chars=max_chars,
    )
    if not cleaned:
        return ""

    if replace_entities:
        cleaned = _URL_RE.sub(" urltoken ", cleaned)
        cleaned = _EMAIL_RE.sub(" emailtoken ", cleaned)
        cleaned = _MONEY_RE.sub(" moneytoken ", cleaned)
        cleaned = _CURRENCY_SYMBOL_RE.sub(" currencytoken ", cleaned)
        cleaned = _PHONE_RE.sub(" phonetoken ", cleaned)
        cleaned = _NUMBER_RE.sub(" numtoken ", cleaned)

    if lowercase:
        cleaned = cleaned.lower()

    cleaned = _WHITESPACE_RE.sub(" ", cleaned).strip()
    return cleaned


def extract_structural_vector(
    text: str,
    *,
    repair_mojibake: bool = True,
    unescape_html: bool = True,
    max_chars: int = MAX_INPUT_CHARS,
) -> list[float]:
    """Compute lightweight, scale-stable numeric signals from the raw message."""
    cleaned = preclean_raw_text(
        text,
        repair_mojibake=repair_mojibake,
        unescape_html=unescape_html,
        max_chars=max_chars,
    )
    n_chars = len(cleaned)
    if n_chars == 0:
        return [0.0] * len(STRUCTURAL_FEATURE_NAMES)

    words = cleaned.split()
    n_words = len(words)
    n_digits = sum(ch.isdigit() for ch in cleaned)
    alpha_chars = [ch for ch in cleaned if ch.isalpha()]
    n_alpha = len(alpha_chars)
    n_upper = sum(ch.isupper() for ch in alpha_chars)
    n_excl = cleaned.count("!")
    n_quest = cleaned.count("?")

    has_url = 1.0 if _URL_RE.search(cleaned) else 0.0
    has_email = 1.0 if _EMAIL_RE.search(cleaned) else 0.0
    has_currency = 1.0 if _CURRENCY_SYMBOL_RE.search(cleaned) else 0.0
    has_phone = 1.0 if _PHONE_RE.search(cleaned) else 0.0

    return [
        math.log1p(n_chars),
        math.log1p(n_words),
        n_digits / n_chars,
        (n_upper / n_alpha) if n_alpha > 0 else 0.0,
        math.log1p(n_excl),
        math.log1p(n_quest),
        has_url,
        has_email,
        has_currency,
        has_phone,
    ]


def extract_signal_flags(
    text: str,
    *,
    repair_mojibake: bool = True,
    unescape_html: bool = True,
    max_chars: int = MAX_INPUT_CHARS,
) -> list[dict[str, Any]]:
    """Return human-readable structural signal flags for explainable inference."""
    cleaned = preclean_raw_text(
        text,
        repair_mojibake=repair_mojibake,
        unescape_html=unescape_html,
        max_chars=max_chars,
    )
    if not cleaned:
        return []

    flags: list[dict[str, Any]] = []
    if _URL_RE.search(cleaned):
        flags.append({"signal": "url_detected", "label": "Contains URL or domain"})
    if _EMAIL_RE.search(cleaned):
        flags.append({"signal": "email_detected", "label": "Contains email address"})
    if _CURRENCY_SYMBOL_RE.search(cleaned) or _MONEY_RE.search(cleaned):
        flags.append({"signal": "currency_detected", "label": "Mentions currency or pricing"})
    if _PHONE_RE.search(cleaned):
        flags.append(
            {"signal": "phone_or_shortcode", "label": "Contains phone number or shortcode"}
        )

    n_excl = cleaned.count("!")
    if n_excl >= 2:
        flags.append(
            {"signal": "excessive_exclamation", "label": f"Multiple exclamation marks ({n_excl})"}
        )

    alpha_chars = [ch for ch in cleaned if ch.isalpha()]
    if len(alpha_chars) >= 10:
        upper_ratio = sum(ch.isupper() for ch in alpha_chars) / len(alpha_chars)
        if upper_ratio >= 0.4:
            flags.append(
                {
                    "signal": "high_uppercase_ratio",
                    "label": f"High uppercase usage ({upper_ratio:.0%})",
                }
            )

    digit_ratio = sum(ch.isdigit() for ch in cleaned) / len(cleaned)
    if digit_ratio >= 0.12:
        flags.append(
            {
                "signal": "digit_heavy",
                "label": f"High digit density ({digit_ratio:.0%})",
            }
        )

    return flags


class TextNormalizer(BaseEstimator, TransformerMixin):
    """Scikit-learn transformer applying canonical SpamShield normalization."""

    def __init__(
        self,
        repair_mojibake: bool = True,
        unescape_html: bool = True,
        replace_entities: bool = True,
        lowercase: bool = True,
        max_chars: int = MAX_INPUT_CHARS,
    ) -> None:
        self.repair_mojibake = repair_mojibake
        self.unescape_html = unescape_html
        self.replace_entities = replace_entities
        self.lowercase = lowercase
        self.max_chars = max_chars

    def fit(self, X: Iterable[str], y: Any = None) -> TextNormalizer:  # noqa: N803
        return self

    def transform(self, X: Iterable[str]) -> list[str]:  # noqa: N803
        return [
            normalize_text(
                text,
                repair_mojibake=self.repair_mojibake,
                unescape_html=self.unescape_html,
                replace_entities=self.replace_entities,
                lowercase=self.lowercase,
                max_chars=self.max_chars,
            )
            for text in X
        ]

    def get_feature_names_out(self, input_features: Sequence[str] | None = None) -> np.ndarray:
        """Pass-through names so ``Pipeline(normalize, tfidf).get_feature_names_out()`` works.

        Normalization maps text to text and creates no features of its own; the downstream
        vectorizer defines the real vocabulary. Without this method, sklearn cannot resolve
        feature names through the pipeline and per-message term attributions come back empty.
        """
        return np.asarray(list(input_features) if input_features is not None else [], dtype=object)


class StructuralFeatureExtractor(BaseEstimator, TransformerMixin):
    """Scikit-learn transformer extracting compact structural SMS indicators."""

    def __init__(
        self,
        repair_mojibake: bool = True,
        unescape_html: bool = True,
        max_chars: int = MAX_INPUT_CHARS,
    ) -> None:
        self.repair_mojibake = repair_mojibake
        self.unescape_html = unescape_html
        self.max_chars = max_chars

    def fit(self, X: Iterable[str], y: Any = None) -> StructuralFeatureExtractor:  # noqa: N803
        return self

    def transform(self, X: Iterable[str]) -> np.ndarray:  # noqa: N803
        rows = [
            extract_structural_vector(
                text,
                repair_mojibake=self.repair_mojibake,
                unescape_html=self.unescape_html,
                max_chars=self.max_chars,
            )
            for text in X
        ]
        if not rows:
            return np.empty((0, len(STRUCTURAL_FEATURE_NAMES)), dtype=np.float64)
        arr = np.asarray(rows, dtype=np.float64)
        return np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    def get_feature_names_out(self, input_features: Sequence[str] | None = None) -> np.ndarray:
        return np.asarray(STRUCTURAL_FEATURE_NAMES, dtype=object)
