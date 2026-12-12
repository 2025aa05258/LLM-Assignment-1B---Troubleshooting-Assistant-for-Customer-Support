"""Validate SFT JSONL shape, quality, duplicates, and source traceability."""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import re
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from src.dataset.source_grounding import load_corpus_pages, normalize_evidence

LOGGER = logging.getLogger(__name__)
REQUIRED_FIELDS = {"instruction", "response"}
SOURCE_CITATION = re.compile(
    r"\[Source: .+?, PDF p{1,2}\. \d+(?:-\d+)?(?:, \d+)*\.\]"
)


def _read_jsonl(path: Path) -> tuple[list[dict[str, Any]], list[str]]:
    records: list[dict[str, Any]] = []
    errors: list[str] = []
    if not path.is_file():
        return [], [f"File not found: {path}"]

    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            errors.append(f"{path}:{line_number}: blank JSONL line")
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as error:
            errors.append(f"{path}:{line_number}: invalid JSON: {error.msg}")
            continue
        if not isinstance(record, dict):
            errors.append(f"{path}:{line_number}: each JSONL line must be an object")
            continue
        records.append(record)
    return records, errors


def _instruction_hash(instruction: str) -> str:
    return hashlib.sha256(instruction.encode("utf-8")).hexdigest()


def validate_dataset(
    dataset_path: Path,
    provenance_path: Path,
    corpus_directory: Path,
    minimum_instruction_words: int = 7,
    minimum_response_words: int = 30,
    near_duplicate_threshold: float = 0.92,
    minimum_examples: int = 40,
    maximum_examples: int = 50,
    maximum_template_share: float = 0.20,
) -> dict[str, Any]:
    """Validate every row and raise ValueError when any check fails."""
    if minimum_response_words < 30:
        raise ValueError("minimum_response_words must be at least 30")
    records, errors = _read_jsonl(dataset_path)
    provenance, provenance_errors = _read_jsonl(provenance_path)
    errors.extend(provenance_errors)

    seen_instructions: dict[str, int] = {}
    seen_pairs: dict[tuple[str, str], int] = {}
    normalized_instructions: list[tuple[int, str]] = []
    instruction_templates: dict[str, int] = {}
    provenance_by_hash: dict[str, tuple[int, dict[str, Any]]] = {}

    for line_number, metadata in enumerate(provenance, 1):
        digest = metadata.get("instruction_sha256")
        if not isinstance(digest, str) or not digest:
            errors.append(
                f"{provenance_path}:{line_number}: missing instruction_sha256"
            )
            continue
        if digest in provenance_by_hash:
            errors.append(
                f"{provenance_path}:{line_number}: duplicate provenance hash"
            )
        provenance_by_hash[digest] = (line_number, metadata)

    for index, record in enumerate(records, 1):
        if set(record) != REQUIRED_FIELDS:
            errors.append(
                f"{dataset_path}:{index}: expected exactly {sorted(REQUIRED_FIELDS)}, "
                f"got {sorted(record)}"
            )
            continue

        instruction = record["instruction"]
        response = record["response"]
        if not isinstance(instruction, str) or not instruction.strip():
            errors.append(f"{dataset_path}:{index}: instruction must be non-empty text")
            continue
        if not isinstance(response, str) or not response.strip():
            errors.append(f"{dataset_path}:{index}: response must be non-empty text")
            continue

        instruction_words = instruction.split()
        response_words = response.split()
        if len(instruction_words) < minimum_instruction_words:
            errors.append(f"{dataset_path}:{index}: instruction is too short")
        if len(response_words) < minimum_response_words:
            errors.append(f"{dataset_path}:{index}: response is too short")
        if not instruction.rstrip().endswith("?"):
            errors.append(f"{dataset_path}:{index}: instruction should be a question")
        if not SOURCE_CITATION.search(response):
            errors.append(
                f"{dataset_path}:{index}: response lacks a source/page citation"
            )
        if any(marker in response.casefold() for marker in ("todo", "tbd", "lorem ipsum")):
            errors.append(f"{dataset_path}:{index}: response contains a draft placeholder")

        normalized_instruction = normalize_evidence(instruction)
        normalized_response = normalize_evidence(response)
        instruction_words_normalized = normalized_instruction.split()
        template = " ".join(instruction_words_normalized[:4])
        instruction_templates[template] = instruction_templates.get(template, 0) + 1
        if normalized_instruction in seen_instructions:
            errors.append(
                f"{dataset_path}:{index}: duplicate instruction from line "
                f"{seen_instructions[normalized_instruction]}"
            )
        else:
            seen_instructions[normalized_instruction] = index

        pair = (normalized_instruction, normalized_response)
        if pair in seen_pairs:
            errors.append(
                f"{dataset_path}:{index}: duplicate instruction-response pair from line "
                f"{seen_pairs[pair]}"
            )
        else:
            seen_pairs[pair] = index
        normalized_instructions.append((index, normalized_instruction))

        digest = _instruction_hash(instruction)
        provenance_entry = provenance_by_hash.get(digest)
        if provenance_entry is None:
            errors.append(f"{dataset_path}:{index}: no matching provenance record")
            continue
        provenance_line, metadata = provenance_entry
        if not isinstance(metadata.get("sources"), list) or not metadata["sources"]:
            errors.append(
                f"{provenance_path}:{provenance_line}: no source references"
            )
            continue

        for source in metadata["sources"]:
            filename = source.get("filename")
            pages = source.get("pages")
            evidence = source.get("evidence")
            if (
                not isinstance(filename, str)
                or not isinstance(pages, list)
                or not pages
                or not isinstance(evidence, list)
                or not evidence
            ):
                errors.append(
                    f"{provenance_path}:{provenance_line}: malformed source reference"
                )
                continue
            corpus_path = corpus_directory / f"{Path(filename).stem}.txt"
            try:
                corpus_pages = load_corpus_pages(corpus_path)
            except (FileNotFoundError, ValueError) as error:
                errors.append(
                    f"{provenance_path}:{provenance_line}: {error}"
                )
                continue
            missing_pages = [page for page in pages if page not in corpus_pages]
            if missing_pages:
                errors.append(
                    f"{provenance_path}:{provenance_line}: missing pages "
                    f"{missing_pages} in {corpus_path.name}"
                )
                continue
            cited_text = normalize_evidence(
                "\n".join(corpus_pages[page] for page in pages)
            )
            for fragment in evidence:
                if (
                    not isinstance(fragment, str)
                    or normalize_evidence(fragment) not in cited_text
                ):
                    errors.append(
                        f"{provenance_path}:{provenance_line}: evidence not found "
                        f"in {corpus_path.name} page(s) {pages}"
                    )

    if len(records) != len(provenance):
        errors.append(
            f"Dataset/provenance record counts differ: {len(records)} != "
            f"{len(provenance)}"
        )

    for current_index, (line_number, current) in enumerate(normalized_instructions):
        for previous_line, previous in normalized_instructions[:current_index]:
            similarity = SequenceMatcher(None, previous, current).ratio()
            if similarity >= near_duplicate_threshold:
                errors.append(
                    f"{dataset_path}:{line_number}: near-duplicate instruction "
                    f"of line {previous_line} (similarity {similarity:.3f})"
                )

    if not minimum_examples <= len(records) <= maximum_examples:
        errors.append(
            f"{dataset_path}: dataset must contain {minimum_examples}-"
            f"{maximum_examples} examples; found {len(records)}"
        )

    for template, count in sorted(instruction_templates.items()):
        template_share = count / len(records) if records else 0
        if template_share > maximum_template_share:
            errors.append(
                f"{dataset_path}: instruction template {template!r} appears "
                f"{count}/{len(records)} times ({template_share:.1%})"
            )

    result = {
        "valid": not errors,
        "record_count": len(records),
        "provenance_record_count": len(provenance),
        "required_fields": sorted(REQUIRED_FIELDS),
        "exact_duplicate_instruction_count": 0,
        "near_duplicate_threshold": near_duplicate_threshold,
        "errors": errors,
    }
    if errors:
        raise ValueError(
            "Dataset validation failed:\n- " + "\n- ".join(errors)
        )
    return result


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--dataset",
        type=Path,
        default=Path("datasets/instruction_dataset.jsonl"),
    )
    parser.add_argument(
        "--provenance",
        type=Path,
        default=Path("datasets/instruction_dataset_provenance.jsonl"),
    )
    parser.add_argument("--corpus-dir", type=Path, default=Path("data/domain_corpus"))
    parser.add_argument("--minimum-response-words", type=int, default=30)
    parser.add_argument("--near-duplicate-threshold", type=float, default=0.92)
    parser.add_argument("--minimum-examples", type=int, default=40)
    parser.add_argument("--maximum-examples", type=int, default=50)
    parser.add_argument("--maximum-template-share", type=float, default=0.20)
    return parser.parse_args()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    arguments = _parse_args()
    result = validate_dataset(
        arguments.dataset,
        arguments.provenance,
        arguments.corpus_dir,
        minimum_response_words=arguments.minimum_response_words,
        near_duplicate_threshold=arguments.near_duplicate_threshold,
        minimum_examples=arguments.minimum_examples,
        maximum_examples=arguments.maximum_examples,
        maximum_template_share=arguments.maximum_template_share,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
