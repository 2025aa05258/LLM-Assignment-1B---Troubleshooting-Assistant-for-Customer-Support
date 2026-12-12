"""English-language detection with an explicit uncertain/short-text outcome."""

from __future__ import annotations

from dataclasses import dataclass

from langdetect import DetectorFactory, LangDetectException, detect_langs

DetectorFactory.seed = 0


@dataclass(frozen=True)
class LanguageResult:
    """Language decision and confidence for an extracted text unit."""

    language: str
    probability: float | None
    status: str


def detect_english(
    text: str,
    minimum_probability: float = 0.80,
    minimum_letters: int = 50,
) -> LanguageResult:
    """Detect English; retain text too short or too technical to classify."""
    letter_count = sum(character.isalpha() for character in text)
    if letter_count < minimum_letters:
        return LanguageResult("undetermined", None, "uncertain_retained")

    try:
        predictions = detect_langs(text)
    except LangDetectException:
        return LanguageResult("undetermined", None, "uncertain_retained")

    english_probability = next(
        (prediction.prob for prediction in predictions if prediction.lang == "en"),
        0.0,
    )
    status = (
        "retained_english"
        if english_probability >= minimum_probability
        else "removed_non_english"
    )
    return LanguageResult("en" if english_probability else "other", english_probability, status)
