"""Exact and near-duplicate decisions for files, pages, and text sections."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from typing import Sequence

from src.preprocessing.text_cleaner import normalize_for_comparison


@dataclass(frozen=True)
class DuplicateMatch:
    """The duplicate unit index and its first retained matching unit."""

    duplicate_index: int
    original_index: int
    similarity: float
    method: str


def _shingles(text: str, width: int = 5) -> set[tuple[str, ...]]:
    words = normalize_for_comparison(text).split()
    if not words:
        return set()
    if len(words) < width:
        return {tuple(words)}
    return {tuple(words[index : index + width]) for index in range(len(words) - width + 1)}


def _jaccard_similarity(left: set[tuple[str, ...]], right: set[tuple[str, ...]]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def find_duplicates(
    texts: Sequence[str],
    similarity_threshold: float,
    minimum_chars: int = 200,
) -> list[DuplicateMatch]:
    """Find exact hashes first, then near matches using word-shingle Jaccard.

    Input order determines which occurrence is retained. Units with markedly
    different lengths are not compared as near duplicates.
    """
    matches: list[DuplicateMatch] = []
    kept_indexes: list[int] = []
    hashes: dict[str, int] = {}
    shingles: dict[int, set[tuple[str, ...]]] = {}

    for index, text in enumerate(texts):
        normalized = normalize_for_comparison(text)
        if not normalized:
            kept_indexes.append(index)
            continue

        digest = hashlib.sha256(normalized.encode("utf-8")).hexdigest()
        if digest in hashes:
            matches.append(
                DuplicateMatch(index, hashes[digest], 1.0, "exact_sha256")
            )
            continue

        candidate = None
        candidate_similarity = 0.0
        if len(normalized) >= minimum_chars:
            current_shingles = _shingles(normalized)
            for kept_index in kept_indexes:
                kept_text = normalize_for_comparison(texts[kept_index])
                if len(kept_text) < minimum_chars:
                    continue
                length_ratio = min(len(normalized), len(kept_text)) / max(
                    len(normalized), len(kept_text)
                )
                if length_ratio < 0.80:
                    continue
                score = _jaccard_similarity(
                    current_shingles,
                    shingles[kept_index],
                )
                if score > candidate_similarity:
                    candidate = kept_index
                    candidate_similarity = score

        if candidate is not None and candidate_similarity >= similarity_threshold:
            matches.append(
                DuplicateMatch(
                    index,
                    candidate,
                    candidate_similarity,
                    "five_word_shingle_jaccard",
                )
            )
            continue

        hashes[digest] = index
        kept_indexes.append(index)
        if len(normalized) >= minimum_chars:
            shingles[index] = _shingles(normalized)

    return matches


def split_sections(text: str) -> list[str]:
    """Split extracted page text into paragraph-like sections."""
    return [section.strip() for section in re.split(r"\n\s*\n", text) if section.strip()]
