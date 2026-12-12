"""Command-line entry point for PDF extraction and corpus cleaning."""

from __future__ import annotations

import argparse
import json
import logging
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from src.data_collection.pdf_extractor import extract_pdf
from src.preprocessing.corpus_statistics import (
    DocumentState,
    PageState,
    largest_reduction,
    snapshot,
    stage_record,
)
from src.preprocessing.deduplicator import find_duplicates, split_sections
from src.preprocessing.language_filter import detect_english
from src.preprocessing.text_cleaner import clean_text

LOGGER = logging.getLogger(__name__)


@dataclass(frozen=True)
class PipelineConfig:
    """Configurable thresholds and minimum source requirements."""

    minimum_sources: int = 5
    minimum_page_characters: int = 100
    minimum_document_characters: int = 1_000
    minimum_section_characters: int = 250
    near_file_similarity: float = 0.985
    near_page_similarity: float = 0.92
    near_section_similarity: float = 0.94
    minimum_english_probability: float = 0.80

    def __post_init__(self) -> None:
        if self.minimum_sources < 1:
            raise ValueError("minimum_sources must be at least 1")
        if min(
            self.minimum_page_characters,
            self.minimum_document_characters,
            self.minimum_section_characters,
        ) < 1:
            raise ValueError("Character thresholds must be positive")
        for name, value in (
            ("near_file_similarity", self.near_file_similarity),
            ("near_page_similarity", self.near_page_similarity),
            ("near_section_similarity", self.near_section_similarity),
            ("minimum_english_probability", self.minimum_english_probability),
        ):
            if not 0 <= value <= 1:
                raise ValueError(f"{name} must be between 0 and 1")


def _record_removal(
    audit: list[dict[str, Any]],
    unit: str,
    stage: str,
    reason: str,
    **details: Any,
) -> None:
    audit.append({"unit": unit, "stage": stage, "reason": reason, **details})


def _remove_document(
    document: DocumentState,
    stage: str,
    reason: str,
    audit: list[dict[str, Any]],
    **details: Any,
) -> None:
    if not document.active:
        return
    document.active = False
    document.removal_stage = stage
    document.removal_reason = reason
    for page in document.pages:
        page.active = False
        page.removal_stage = stage
        page.removal_reason = reason
    _record_removal(
        audit,
        "file",
        stage,
        reason,
        source_pdf=document.pdf_path.name,
        page_count=len(document.pages),
        **details,
    )


def _remove_page(
    page: PageState,
    stage: str,
    reason: str,
    audit: list[dict[str, Any]],
    **details: Any,
) -> None:
    if not page.active:
        return
    page.active = False
    page.removal_stage = stage
    page.removal_reason = reason
    _record_removal(
        audit,
        "page",
        stage,
        reason,
        source_pdf=page.source_pdf,
        page_number=page.page_number,
        characters=len(page.text),
        **details,
    )


def _active_document_text(document: DocumentState) -> str:
    return "\n".join(page.text for page in document.pages if page.active)


def _remove_documents_below_minimum(
    documents: list[DocumentState],
    stage: str,
    minimum_characters: int,
    audit: list[dict[str, Any]],
) -> None:
    for document in documents:
        if not document.active:
            continue
        text_characters = len(_active_document_text(document))
        if text_characters < minimum_characters:
            _remove_document(
                document,
                stage,
                "document_below_minimum_length",
                audit,
                characters=text_characters,
                minimum_characters=minimum_characters,
            )


def _write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _write_corpus_outputs(
    documents: list[DocumentState],
    corpus_directory: Path,
) -> tuple[list[str], list[str]]:
    """Write retained PDFs as TXT and remove obsolete TXT outputs from prior runs."""
    corpus_directory.mkdir(parents=True, exist_ok=True)
    retained_txt_files: list[str] = []
    for document in documents:
        if not document.active:
            continue
        page_blocks = [
            f"[Page {page.page_number}]\n{page.text}"
            for page in document.pages
            if page.active and page.text.strip()
        ]
        if not page_blocks:
            continue
        output_path = corpus_directory / f"{document.pdf_path.stem}.txt"
        output_path.write_text("\n\n".join(page_blocks) + "\n", encoding="utf-8")
        retained_txt_files.append(output_path.name)

    stale_txt_files = sorted(
        path.name
        for path in corpus_directory.glob("*.txt")
        if path.name not in retained_txt_files
    )
    for filename in stale_txt_files:
        (corpus_directory / filename).unlink()
        LOGGER.info("Removed stale generated corpus output: %s", filename)
    return retained_txt_files, stale_txt_files


def run_pipeline(
    raw_directory: Path,
    corpus_directory: Path,
    report_path: Path,
    config: PipelineConfig = PipelineConfig(),
) -> dict[str, Any]:
    """Extract and clean PDFs, retaining a complete stage and removal audit."""
    pdf_paths = sorted(raw_directory.glob("*.pdf"))
    if len(pdf_paths) < config.minimum_sources:
        raise ValueError(
            f"Found {len(pdf_paths)} PDF(s) in {raw_directory}; "
            f"at least {config.minimum_sources} are required."
        )

    extraction_errors: list[dict[str, str]] = []
    documents: list[DocumentState] = []
    for pdf_path in pdf_paths:
        try:
            extraction = extract_pdf(pdf_path)
        except Exception as error:
            LOGGER.exception("PDF extraction failed for %s", pdf_path)
            extraction_errors.append(
                {
                    "source_pdf": pdf_path.name,
                    "error_type": type(error).__name__,
                    "error": str(error),
                }
            )
            continue
        documents.append(
            DocumentState(
                pdf_path=pdf_path,
                pages=[
                    PageState(
                        source_pdf=page.source_pdf,
                        page_number=page.page_number,
                        text=clean_text(page.text),
                        needs_ocr=page.needs_ocr,
                    )
                    for page in extraction.pages
                ],
            )
        )

    total_pages = sum(len(document.pages) for document in documents)
    initial = {
        "source_pdfs": len(pdf_paths),
        "extracted_txt_files": 0,
        "total_pages_processed": 0,
        "files_retained": len(pdf_paths),
        "files_removed": 0,
        "pages_retained": 0,
        "pages_removed": 0,
        "characters_retained": 0,
        "characters_removed": 0,
    }
    extraction_snapshot = snapshot(documents, total_pages)
    stages = [
        stage_record(
            "extraction",
            initial,
            extraction_snapshot,
            "PyMuPDF page.get_text('text', sort=True)",
            {"page_by_page": True, "ocr_detection": "flag pages with no text"},
        )
    ]
    audit: list[dict[str, Any]] = []
    language_decisions: list[dict[str, Any]] = []

    if extraction_errors:
        report = {
            "status": "failed",
            "configuration": asdict(config),
            "source_pdfs": [path.name for path in pdf_paths],
            "extraction_failures": extraction_errors,
            "ocr_required_pages": [
                {
                    "source_pdf": page.source_pdf,
                    "page_number": page.page_number,
                }
                for document in documents
                for page in document.pages
                if page.needs_ocr
            ],
            "stages": stages,
            "audit_log": audit,
        }
        _write_report(report_path, report)
        raise RuntimeError(
            f"Extraction failed for {len(extraction_errors)} PDF(s); "
            f"details saved to {report_path}."
        )

    if len(documents) < config.minimum_sources:
        raise RuntimeError(
            f"Only {len(documents)} PDF(s) could be extracted; "
            f"{config.minimum_sources} are required."
        )

    # Length filter: explicitly exclude image-only pages and short pages/files.
    before = snapshot(documents, total_pages)
    for document in documents:
        for page in document.pages:
            if page.needs_ocr:
                _remove_page(
                    page,
                    "length_filter",
                    "no_extractable_text_ocr_required",
                    audit,
                )
            elif len(page.text) < config.minimum_page_characters:
                _remove_page(
                    page,
                    "length_filter",
                    "page_below_minimum_length",
                    audit,
                    minimum_characters=config.minimum_page_characters,
                )
    _remove_documents_below_minimum(
        documents,
        "length_filter",
        config.minimum_document_characters,
        audit,
    )
    after = snapshot(documents, total_pages)
    stages.append(
        stage_record(
            "length_filter",
            before,
            after,
            "Character-count thresholds after conservative text cleanup",
            {
                "minimum_page_characters": config.minimum_page_characters,
                "minimum_document_characters": config.minimum_document_characters,
            },
        )
    )

    # Whole-file duplicates are checked before page and paragraph deduplication.
    before = snapshot(documents, total_pages)
    active_documents = [document for document in documents if document.active]
    file_duplicates = find_duplicates(
        [_active_document_text(document) for document in active_documents],
        config.near_file_similarity,
        minimum_chars=config.minimum_document_characters,
    )
    for match in file_duplicates:
        duplicate = active_documents[match.duplicate_index]
        original = active_documents[match.original_index]
        _remove_document(
            duplicate,
            "file_deduplication",
            match.method,
            audit,
            duplicate_of=original.pdf_path.name,
            similarity=match.similarity,
        )
    after = snapshot(documents, total_pages)
    stages.append(
        stage_record(
            "file_deduplication",
            before,
            after,
            "SHA-256 of normalized full text; five-word shingle Jaccard for near matches",
            {
                "near_similarity_threshold": config.near_file_similarity,
                "minimum_characters_for_near_comparison": config.minimum_document_characters,
            },
        )
    )

    # Exact/near page duplicates are detected across all still-retained files.
    before = snapshot(documents, total_pages)
    page_refs = [
        page
        for document in documents
        if document.active
        for page in document.pages
        if page.active
    ]
    page_duplicates = find_duplicates(
        [page.text for page in page_refs],
        config.near_page_similarity,
        minimum_chars=config.minimum_page_characters,
    )
    for match in page_duplicates:
        duplicate = page_refs[match.duplicate_index]
        original = page_refs[match.original_index]
        _remove_page(
            duplicate,
            "page_deduplication",
            match.method,
            audit,
            duplicate_of={
                "source_pdf": original.source_pdf,
                "page_number": original.page_number,
            },
            similarity=match.similarity,
        )
    _remove_documents_below_minimum(
        documents,
        "page_deduplication",
        config.minimum_document_characters,
        audit,
    )
    after = snapshot(documents, total_pages)
    stages.append(
        stage_record(
            "page_deduplication",
            before,
            after,
            "SHA-256 of normalized page text; five-word shingle Jaccard for near matches",
            {
                "near_similarity_threshold": config.near_page_similarity,
                "minimum_characters_for_near_comparison": config.minimum_page_characters,
            },
        )
    )

    # Dedupe substantive paragraph-like sections; short headings stay intact.
    before = snapshot(documents, total_pages)
    section_refs: list[tuple[PageState, int, str]] = []
    for document in documents:
        if not document.active:
            continue
        for page in document.pages:
            if not page.active:
                continue
            for section_index, section in enumerate(split_sections(page.text)):
                if len(section) >= config.minimum_section_characters:
                    section_refs.append((page, section_index, section))
    section_duplicates = find_duplicates(
        [section for _, _, section in section_refs],
        config.near_section_similarity,
        minimum_chars=config.minimum_section_characters,
    )
    duplicate_sections: dict[tuple[str, int], set[int]] = {}
    for match in section_duplicates:
        page, section_index, section = section_refs[match.duplicate_index]
        original_page, original_section_index, _ = section_refs[match.original_index]
        page_key = (page.source_pdf, page.page_number)
        duplicate_sections.setdefault(page_key, set()).add(section_index)
        _record_removal(
            audit,
            "section",
            "section_deduplication",
            match.method,
            source_pdf=page.source_pdf,
            page_number=page.page_number,
            section_characters=len(section),
            duplicate_of={
                "source_pdf": original_page.source_pdf,
                "page_number": original_page.page_number,
                "section_index": original_section_index,
            },
            similarity=match.similarity,
        )

    for document in documents:
        if not document.active:
            continue
        for page in document.pages:
            page_key = (page.source_pdf, page.page_number)
            if not page.active or page_key not in duplicate_sections:
                continue
            sections = split_sections(page.text)
            removed_indexes = duplicate_sections[page_key]
            page.text = "\n\n".join(
                section
                for index, section in enumerate(sections)
                if index not in removed_indexes
            )
            if len(page.text) < config.minimum_page_characters:
                _remove_page(
                    page,
                    "section_deduplication",
                    "page_below_minimum_length_after_section_deduplication",
                    audit,
                    minimum_characters=config.minimum_page_characters,
                )
    _remove_documents_below_minimum(
        documents,
        "section_deduplication",
        config.minimum_document_characters,
        audit,
    )
    after = snapshot(documents, total_pages)
    stages.append(
        stage_record(
            "section_deduplication",
            before,
            after,
            "SHA-256 and five-word shingle Jaccard on paragraph-like sections",
            {
                "near_similarity_threshold": config.near_section_similarity,
                "minimum_section_characters": config.minimum_section_characters,
            },
        )
    )

    # Keep uncertain short/command-heavy pages and disclose that decision.
    before = snapshot(documents, total_pages)
    for document in documents:
        if not document.active:
            continue
        for page in document.pages:
            if not page.active:
                continue
            language = detect_english(
                page.text,
                minimum_probability=config.minimum_english_probability,
            )
            language_decisions.append(
                {
                    "source_pdf": page.source_pdf,
                    "page_number": page.page_number,
                    "language": language.language,
                    "probability": language.probability,
                    "status": language.status,
                }
            )
            if language.status == "removed_non_english":
                _remove_page(
                    page,
                    "language_filter",
                    "english_probability_below_threshold",
                    audit,
                    detected_language=language.language,
                    english_probability=language.probability,
                    minimum_probability=config.minimum_english_probability,
                )
    _remove_documents_below_minimum(
        documents,
        "language_filter",
        config.minimum_document_characters,
        audit,
    )
    after = snapshot(documents, total_pages)
    stages.append(
        stage_record(
            "language_filter",
            before,
            after,
            "langdetect language probabilities; short/uncertain text is retained and flagged",
            {
                "minimum_english_probability": config.minimum_english_probability,
                "minimum_letters_before_detection": 50,
                "uncertain_text_policy": "retain",
            },
        )
    )

    retained_txt_files, stale_txt_files = _write_corpus_outputs(
        documents,
        corpus_directory,
    )
    for filename in stale_txt_files:
        _record_removal(
            audit,
            "generated_txt_file",
            "output_refresh",
            "not_in_current_retained_source_set",
            filename=filename,
        )

    final_snapshot = snapshot(documents, total_pages)
    report: dict[str, Any] = {
        "status": "completed",
        "variant": "V2",
        "use_case": "Troubleshooting Assistant for Customer Support",
        "domain": "Telecom / SaaS / Cloud Infrastructure",
        "objective": (
            "Support ticket deflection for documented routine Tier-1 issues"
        ),
        "configuration": asdict(config),
        "tools_and_methods": {
            "pdf_extraction": "PyMuPDF (pymupdf), page.get_text('text', sort=True)",
            "text_cleanup": "Python re/string operations; conservative whitespace cleanup",
            "exact_duplicates": "hashlib SHA-256 over whitespace/case-normalized text",
            "near_duplicates": "five-word shingle Jaccard similarity",
            "english_detection": "langdetect.detect_langs with deterministic seed",
            "statistics": "Python standard library; JSON report",
        },
        "source_pdfs": [path.name for path in pdf_paths],
        "total_pages_processed": total_pages,
        "ocr_required_pages": [
            {
                "source_pdf": page.source_pdf,
                "page_number": page.page_number,
            }
            for document in documents
            for page in document.pages
            if page.needs_ocr
        ],
        "extraction_failures": extraction_errors,
        "stages": stages,
        "final": final_snapshot,
        "retained_txt_files": retained_txt_files,
        "stale_output_files_removed": stale_txt_files,
        "removal_counts_by_stage": {
            stage["stage"]: stage["removed"]["files"] for stage in stages
        },
        "largest_reduction": largest_reduction(stages),
        "language_decisions": language_decisions,
        "audit_log": audit,
    }
    _write_report(report_path, report)
    return report


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw_pdfs"))
    parser.add_argument("--corpus-dir", type=Path, default=Path("data/domain_corpus"))
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/corpus_statistics.json"),
    )
    parser.add_argument("--minimum-sources", type=int, default=5)
    parser.add_argument("--minimum-page-characters", type=int, default=100)
    parser.add_argument("--minimum-document-characters", type=int, default=1_000)
    parser.add_argument("--minimum-section-characters", type=int, default=250)
    parser.add_argument("--near-file-similarity", type=float, default=0.985)
    parser.add_argument("--near-page-similarity", type=float, default=0.92)
    parser.add_argument("--near-section-similarity", type=float, default=0.94)
    parser.add_argument("--minimum-english-probability", type=float, default=0.80)
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    arguments = _parse_args()
    config = PipelineConfig(
        minimum_sources=arguments.minimum_sources,
        minimum_page_characters=arguments.minimum_page_characters,
        minimum_document_characters=arguments.minimum_document_characters,
        minimum_section_characters=arguments.minimum_section_characters,
        near_file_similarity=arguments.near_file_similarity,
        near_page_similarity=arguments.near_page_similarity,
        near_section_similarity=arguments.near_section_similarity,
        minimum_english_probability=arguments.minimum_english_probability,
    )
    report = run_pipeline(
        arguments.raw_dir,
        arguments.corpus_dir,
        arguments.report,
        config,
    )
    LOGGER.info(
        "Pipeline completed: %d retained document(s), %d page(s), %d characters.",
        report["final"]["files_retained"],
        report["final"]["pages_retained"],
        report["final"]["characters_retained"],
    )
    print(json.dumps(report["final"], indent=2))


if __name__ == "__main__":
    main()
