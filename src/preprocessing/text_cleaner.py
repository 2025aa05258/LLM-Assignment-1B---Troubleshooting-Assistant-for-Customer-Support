"""Conservative text normalization that preserves technical content."""

from __future__ import annotations

import re


def clean_text(text: str) -> str:
    """Remove extraction artifacts while preserving words, commands, and lines."""
    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\f", "\n")
    text = "\n".join(line.rstrip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def normalize_for_comparison(text: str) -> str:
    """Normalize whitespace and case only for duplicate comparisons."""
    return " ".join(clean_text(text).casefold().split())
