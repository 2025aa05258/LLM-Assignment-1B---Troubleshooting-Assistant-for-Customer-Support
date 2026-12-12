"""Corpus snapshots and stage-by-stage cleaning statistics."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Sequence


@dataclass
class PageState:
    """Mutable cleaning state for one extracted PDF page."""

    source_pdf: str
    page_number: int
    text: str
    needs_ocr: bool = False
    original_characters: int | None = None
    active: bool = True
    removal_stage: str | None = None
    removal_reason: str | None = None

    def __post_init__(self) -> None:
        if self.original_characters is None:
            self.original_characters = len(self.text)


@dataclass
class DocumentState:
    """Mutable cleaning state for one source PDF."""

    pdf_path: Path
    pages: list[PageState] = field(default_factory=list)
    active: bool = True
    removal_stage: str | None = None
    removal_reason: str | None = None


def snapshot(
    documents: Sequence[DocumentState],
    total_pages_processed: int,
) -> dict[str, int]:
    """Count current retained units against the complete extracted corpus."""
    retained_documents = [document for document in documents if document.active]
    retained_pages = [
        page
        for document in retained_documents
        for page in document.pages
        if page.active
    ]
    all_pages = sum(len(document.pages) for document in documents)
    retained_characters = sum(len(page.text) for page in retained_pages)
    total_characters = sum(
        page.original_characters or 0
        for document in documents
        for page in document.pages
    )
    return {
        "source_pdfs": len(documents),
        "extracted_txt_files": sum(
            any(page.active and page.text.strip() for page in document.pages)
            for document in retained_documents
        ),
        "total_pages_processed": total_pages_processed,
        "files_retained": len(retained_documents),
        "files_removed": len(documents) - len(retained_documents),
        "pages_retained": len(retained_pages),
        "pages_removed": all_pages - len(retained_pages),
        "characters_retained": retained_characters,
        "characters_removed": total_characters - retained_characters,
    }


def stage_record(
    name: str,
    before: dict[str, int],
    after: dict[str, int],
    method: str,
    parameters: dict[str, Any],
) -> dict[str, Any]:
    """Describe corpus changes caused by one cleaning stage."""
    return {
        "stage": name,
        "before": before,
        "after": after,
        "removed": {
            "files": max(
                0, before["files_retained"] - after["files_retained"]
            ),
            "pages": max(0, before["pages_retained"] - after["pages_retained"]),
            "characters": max(
                0,
                before["characters_retained"] - after["characters_retained"],
            ),
        },
        "method": method,
        "parameters": parameters,
    }


def largest_reduction(stages: Sequence[dict[str, Any]]) -> dict[str, str | int]:
    """Identify the stage with the largest absolute character reduction."""
    cleaning_stages = [
        stage for stage in stages if stage["stage"] not in {"initial", "extraction"}
    ]
    if not cleaning_stages:
        return {
            "stage": "none",
            "characters_removed": 0,
            "explanation": "No cleaning stages were completed.",
        }

    largest = max(cleaning_stages, key=lambda stage: stage["removed"]["characters"])
    removed = largest["removed"]["characters"]
    return {
        "stage": largest["stage"],
        "characters_removed": removed,
        "explanation": (
            f"{largest['stage']} removed {removed} characters, the largest "
            "absolute text reduction among the completed cleaning stages. "
            f"Method: {largest['method']}."
        ),
    }
