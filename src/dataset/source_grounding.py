"""Helpers for locating cited pages and checking source evidence."""

from __future__ import annotations

import re
from pathlib import Path


PAGE_MARKER = re.compile(r"(?m)^\[Page (\d+)\]\s*$")


def normalize_evidence(text: str) -> str:
    """Normalize whitespace and case without changing words or punctuation."""
    return " ".join(text.casefold().split())


def load_corpus_pages(corpus_path: Path) -> dict[int, str]:
    """Read page-labelled extracted text into a one-based page mapping."""
    if not corpus_path.is_file():
        raise FileNotFoundError(f"Cleaned source text not found: {corpus_path}")

    text = corpus_path.read_text(encoding="utf-8")
    markers = list(PAGE_MARKER.finditer(text))
    if not markers:
        raise ValueError(f"No '[Page N]' markers found in {corpus_path}")

    pages: dict[int, str] = {}
    for index, marker in enumerate(markers):
        start = marker.end()
        end = markers[index + 1].start() if index + 1 < len(markers) else len(text)
        page_number = int(marker.group(1))
        if page_number in pages:
            raise ValueError(f"Duplicate page marker {page_number} in {corpus_path}")
        pages[page_number] = text[start:end].strip()
    return pages
