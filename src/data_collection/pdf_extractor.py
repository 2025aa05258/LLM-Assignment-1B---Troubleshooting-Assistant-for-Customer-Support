"""Page-by-page text extraction with explicit OCR-needed status."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pymupdf

LOGGER = logging.getLogger(__name__)


@dataclass
class ExtractedPage:
    """Text and extraction status for one one-based PDF page."""

    source_pdf: str
    page_number: int
    text: str
    needs_ocr: bool


@dataclass
class ExtractionResult:
    """Extraction output and counts for one source PDF."""

    source_pdf: str
    total_pages: int
    pages: list[ExtractedPage]


def extract_pdf(pdf_path: Path) -> ExtractionResult:
    """Extract every page's selectable text; flag pages with no text for OCR."""
    pages: list[ExtractedPage] = []
    with pymupdf.open(pdf_path) as document:
        for index, page in enumerate(document, start=1):
            text = page.get_text("text", sort=True)
            needs_ocr = not text.strip()
            if needs_ocr:
                LOGGER.warning(
                    "No extractable text in %s page %d; OCR is required.",
                    pdf_path.name,
                    index,
                )
            pages.append(
                ExtractedPage(
                    source_pdf=pdf_path.name,
                    page_number=index,
                    text=text,
                    needs_ocr=needs_ocr,
                )
            )
        total_pages = document.page_count

    if not pages:
        raise ValueError(f"PDF contains no pages: {pdf_path}")
    return ExtractionResult(
        source_pdf=pdf_path.name,
        total_pages=total_pages,
        pages=pages,
    )
