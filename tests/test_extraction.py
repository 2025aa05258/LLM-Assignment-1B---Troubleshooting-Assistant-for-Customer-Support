from pathlib import Path

import pymupdf

from src.data_collection.pdf_extractor import extract_pdf


def _write_pdf(path: Path) -> None:
    document = pymupdf.open()
    first_page = document.new_page()
    first_page.insert_text((72, 72), "A text page for extraction.")
    document.new_page()
    document.save(path)
    document.close()


def test_extract_pdf_keeps_page_boundaries_and_flags_blank_pages(tmp_path: Path) -> None:
    pdf_path = tmp_path / "sample.pdf"
    _write_pdf(pdf_path)

    result = extract_pdf(pdf_path)

    assert result.total_pages == 2
    assert result.pages[0].page_number == 1
    assert "A text page for extraction." in result.pages[0].text
    assert result.pages[0].needs_ocr is False
    assert result.pages[1].page_number == 2
    assert result.pages[1].needs_ocr is True
