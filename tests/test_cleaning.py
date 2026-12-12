from pathlib import Path

from src.preprocessing.deduplicator import find_duplicates
from src.preprocessing.language_filter import detect_english
from src.preprocessing.corpus_statistics import DocumentState, PageState, stage_record
from src.preprocessing.run_pipeline import _write_corpus_outputs
from src.preprocessing.text_cleaner import clean_text


def test_clean_text_preserves_technical_commands() -> None:
    cleaned = clean_text("  Run this:\r\nsudo du -sh /var/log\x00\r\n\r\n\r\n")

    assert cleaned == "Run this:\nsudo du -sh /var/log"


def test_duplicate_detection_reports_exact_and_near_matches() -> None:
    original = (
        "Administrators should review system logs regularly to identify incidents "
        "and document the response process for each affected service. "
    ) * 4
    near_copy = original.replace("affected service", "impacted service", 1)

    matches = find_duplicates(
        [original, original, near_copy],
        similarity_threshold=0.70,
        minimum_chars=100,
    )

    assert [match.method for match in matches] == [
        "exact_sha256",
        "five_word_shingle_jaccard",
    ]
    assert matches[0].original_index == 0
    assert matches[1].original_index == 0


def test_short_technical_content_is_retained_as_uncertain() -> None:
    result = detect_english("ssh -v user@host", minimum_letters=50)

    assert result.status == "uncertain_retained"
    assert result.language == "undetermined"


def test_statistics_do_not_report_extraction_as_content_removal() -> None:
    before = {
        "files_retained": 5,
        "pages_retained": 0,
        "characters_retained": 0,
    }
    after = {
        "files_retained": 5,
        "pages_retained": 100,
        "characters_retained": 10_000,
    }

    record = stage_record("extraction", before, after, "PyMuPDF", {})

    assert record["removed"] == {"files": 0, "pages": 0, "characters": 0}


def test_output_refresh_removes_stale_txt_files(tmp_path: Path) -> None:
    corpus_directory = tmp_path / "corpus"
    corpus_directory.mkdir()
    (corpus_directory / "old-source.txt").write_text("stale", encoding="utf-8")
    document = DocumentState(
        pdf_path=tmp_path / "new-source.pdf",
        pages=[
            PageState(
                source_pdf="new-source.pdf",
                page_number=1,
                text="Current extracted page.",
            )
        ],
    )

    retained, removed = _write_corpus_outputs([document], corpus_directory)

    assert retained == ["new-source.txt"]
    assert removed == ["old-source.txt"]
    assert not (corpus_directory / "old-source.txt").exists()
    assert "[Page 1]" in (corpus_directory / "new-source.txt").read_text(
        encoding="utf-8"
    )
