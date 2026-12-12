"""Build a traceable two-field SFT dataset from manually curated examples."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.dataset.source_grounding import load_corpus_pages, normalize_evidence
from src.dataset.validate_dataset import validate_dataset

LOGGER = logging.getLogger(__name__)


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    """Read JSON objects from a JSONL file with line-specific errors."""
    if not path.is_file():
        raise FileNotFoundError(f"Input JSONL file not found: {path}")

    records: list[dict[str, Any]] = []
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            raise ValueError(f"Blank line in {path} at line {line_number}")
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"Invalid JSON in {path} at line {line_number}: {error}"
            ) from error
        if not isinstance(record, dict):
            raise ValueError(f"Expected a JSON object at {path}:{line_number}")
        records.append(record)
    return records


def _write_jsonl(path: Path, records: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as output_file:
        for record in records:
            output_file.write(
                json.dumps(record, ensure_ascii=False, separators=(",", ":")) + "\n"
            )


def _validate_curated_example(
    example: dict[str, Any],
    corpus_directory: Path,
    source_by_filename: dict[str, dict[str, Any]],
) -> tuple[dict[str, str], list[dict[str, Any]]]:
    """Check a curated pair against its cited cleaned corpus pages."""
    required = {"id", "instruction", "response", "sources"}
    if set(example) != required:
        raise ValueError(
            f"Curated example has keys {sorted(example)}; expected {sorted(required)}"
        )
    if not isinstance(example["sources"], list) or not example["sources"]:
        raise ValueError(f"Example {example['id']} needs at least one source reference")

    instruction = example["instruction"]
    response = example["response"]
    if not isinstance(instruction, str) or not instruction.strip():
        raise ValueError(f"Example {example['id']} has an empty/non-string instruction")
    if not isinstance(response, str) or not response.strip():
        raise ValueError(f"Example {example['id']} has an empty/non-string response")

    provenance_sources: list[dict[str, Any]] = []
    for source in example["sources"]:
        if set(source) != {"filename", "pages", "evidence"}:
            raise ValueError(
                f"Example {example['id']} has an invalid source-reference shape"
            )
        filename = source["filename"]
        pages = source["pages"]
        evidence = source["evidence"]
        if filename not in source_by_filename:
            raise ValueError(
                f"Example {example['id']} references unknown PDF {filename!r}"
            )
        if not isinstance(pages, list) or not pages or not all(
            isinstance(page, int) and page > 0 for page in pages
        ):
            raise ValueError(f"Example {example['id']} has invalid page numbers")
        if not isinstance(evidence, list) or not evidence or not all(
            isinstance(fragment, str) and fragment.strip() for fragment in evidence
        ):
            raise ValueError(f"Example {example['id']} must include evidence text")

        corpus_path = corpus_directory / f"{Path(filename).stem}.txt"
        page_text = load_corpus_pages(corpus_path)
        missing_pages = [page for page in pages if page not in page_text]
        if missing_pages:
            raise ValueError(
                f"Example {example['id']} cites missing pages {missing_pages} "
                f"in {corpus_path.name}"
            )

        cited_text = normalize_evidence(
            "\n".join(page_text[page] for page in pages)
        )
        for fragment in evidence:
            if normalize_evidence(fragment) not in cited_text:
                raise ValueError(
                    f"Evidence for {example['id']} is not present in "
                    f"{corpus_path.name} page(s) {pages}: {fragment!r}"
                )

        metadata = source_by_filename[filename]
        provenance_sources.append(
            {
                "filename": filename,
                "title": metadata["title"],
                "url": metadata["url"],
                "license_name": metadata["license_name"],
                "license_url": metadata["license_url"],
                "pages": pages,
                "evidence": evidence,
            }
        )

    distinct_citations = []
    for source in provenance_sources:
        pages = source["pages"]
        if len(pages) > 1 and pages == list(range(pages[0], pages[-1] + 1)):
            page_label = f"{pages[0]}-{pages[-1]}"
        else:
            page_label = ", ".join(str(page) for page in pages)
        page_prefix = "p." if len(source["pages"]) == 1 else "pp."
        citation = f"{source['title']}, PDF {page_prefix} {page_label}"
        distinct_citations.append(citation)
    citation_text = " ".join(f"[Source: {citation}.]" for citation in distinct_citations)
    response_body = response.strip()
    if "Source:" in response_body:
        response_body, supplied_citation = response_body.rsplit("Source:", 1)
        expected_citation = "; ".join(distinct_citations)
        if supplied_citation.strip().rstrip(".") != expected_citation:
            raise ValueError(
                f"Example {example['id']} has a source citation that does not "
                "match its provenance metadata"
            )
    final_response = f"{response_body.strip()}\n\n{citation_text}"
    return (
        {
            "instruction": instruction.strip(),
            "response": final_response,
        },
        provenance_sources,
    )


def generate_dataset(
    curated_path: Path,
    manifest_path: Path,
    corpus_directory: Path,
    output_path: Path,
    provenance_path: Path,
    report_path: Path,
) -> dict[str, Any]:
    """Validate curated Q&A evidence and write two-field SFT JSONL plus sidecars."""
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    source_by_filename = {
        source["filename"]: source for source in manifest.get("sources", [])
    }
    if not source_by_filename:
        raise ValueError(f"No sources found in manifest: {manifest_path}")

    curated_examples = _read_jsonl(curated_path)
    if not curated_examples:
        raise ValueError(f"No curated examples found in {curated_path}")

    dataset: list[dict[str, str]] = []
    provenance: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for example in curated_examples:
        example_id = example.get("id")
        if not isinstance(example_id, str) or not example_id.strip():
            raise ValueError("Every curated example needs a non-empty id")
        if example_id in seen_ids:
            raise ValueError(f"Duplicate curated example id: {example_id}")
        seen_ids.add(example_id)

        record, record_sources = _validate_curated_example(
            example,
            corpus_directory,
            source_by_filename,
        )
        dataset.append(record)
        provenance.append(
            {
                "example_id": example_id,
                "instruction_sha256": hashlib.sha256(
                    record["instruction"].encode("utf-8")
                ).hexdigest(),
                "sources": record_sources,
            }
        )

    _write_jsonl(output_path, dataset)
    _write_jsonl(provenance_path, provenance)
    validation = validate_dataset(
        output_path,
        provenance_path,
        corpus_directory,
    )
    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "validated",
        "generation_method": "Manually curated from the cleaned source TXT files.",
        "external_llm_used": False,
        "record_count": len(dataset),
        "schema": ["instruction", "response"],
        "dataset_path": str(output_path),
        "provenance_path": str(provenance_path),
        "curated_source_path": str(curated_path),
        "validation": validation,
        "license": manifest.get("sources", [{}])[0].get("license_name"),
        "source_count": len(source_by_filename),
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return report


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--curated",
        type=Path,
        default=Path("datasets/curated_examples.jsonl"),
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path("reports/source_manifest.json"),
    )
    parser.add_argument("--corpus-dir", type=Path, default=Path("data/domain_corpus"))
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("datasets/instruction_dataset.jsonl"),
    )
    parser.add_argument(
        "--provenance",
        type=Path,
        default=Path("datasets/instruction_dataset_provenance.jsonl"),
    )
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/dataset_statistics.json"),
    )
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    arguments = _parse_args()
    report = generate_dataset(
        arguments.curated,
        arguments.manifest,
        arguments.corpus_dir,
        arguments.output,
        arguments.provenance,
        arguments.report,
    )
    LOGGER.info(
        "Generated and validated %d examples at %s",
        report["record_count"],
        report["dataset_path"],
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
