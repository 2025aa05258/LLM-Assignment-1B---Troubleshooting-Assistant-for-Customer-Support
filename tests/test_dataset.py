import hashlib
import json
from pathlib import Path

import pytest

from src.dataset.generate_dataset import _write_jsonl
from src.dataset.split_dataset import split_dataset
from src.dataset.validate_dataset import validate_dataset


SOURCE_FILENAME = "test-guide.pdf"
SOURCE_TEXT = "The documented diagnostic procedure checks the current system status."


def _write_grounded_dataset(
    directory: Path, count: int = 1, evidence: str = SOURCE_TEXT
) -> tuple[Path, Path, Path]:
    corpus_directory = directory / "corpus"
    corpus_directory.mkdir(parents=True, exist_ok=True)
    (corpus_directory / "test-guide.txt").write_text(
        f"[Page 1]\n{SOURCE_TEXT}\n",
        encoding="utf-8",
    )

    dataset_path = directory / "dataset.jsonl"
    provenance_path = directory / "provenance.jsonl"
    questions = [
        "How can an administrator inspect the current system status using the documented procedure?",
        "Which documented procedure should an operator use to check the present system status?",
        "What supported steps help an administrator review the system status today?",
        "How should an operator diagnose a system using the documented status procedure?",
        "Which method does the guide describe for checking system status during support?",
    ]
    records = []
    provenance = []
    for index in range(count):
        instruction = questions[index]
        records.append(
            {
                "instruction": instruction,
                "response": (
                    "Follow the documented diagnostic procedure to check the "
                    "current system status, then use its findings to guide the "
                    "next support action. Verify the relevant service state and "
                    "preserve the documented command sequence for the ticket "
                    "handoff. [Source: Test guide, PDF p. 1.]"
                ),
            }
        )
        provenance.append(
            {
                "example_id": f"example-{index}",
                "instruction_sha256": hashlib.sha256(
                    instruction.encode("utf-8")
                ).hexdigest(),
                "sources": [
                    {
                        "filename": SOURCE_FILENAME,
                        "pages": [1],
                        "evidence": [evidence],
                    }
                ],
            }
        )
    _write_jsonl(dataset_path, records)
    _write_jsonl(provenance_path, provenance)
    return dataset_path, provenance_path, corpus_directory


def test_validate_dataset_accepts_grounded_two_field_records(tmp_path: Path) -> None:
    dataset, provenance, corpus = _write_grounded_dataset(tmp_path)

    result = validate_dataset(
        dataset,
        provenance,
        corpus,
        minimum_examples=1,
        maximum_examples=50,
        maximum_template_share=1.0,
    )

    assert result["valid"] is True
    assert result["record_count"] == 1
    assert result["required_fields"] == ["instruction", "response"]


def test_validate_dataset_rejects_evidence_missing_from_cited_page(
    tmp_path: Path,
) -> None:
    dataset, provenance, corpus = _write_grounded_dataset(
        tmp_path, evidence="An unsupported procedure that is not in this guide."
    )

    with pytest.raises(ValueError, match="evidence not found"):
        validate_dataset(
            dataset,
            provenance,
            corpus,
            minimum_examples=1,
            maximum_examples=50,
            maximum_template_share=1.0,
        )


def test_split_dataset_is_deterministic_and_keeps_provenance_aligned(
    tmp_path: Path,
) -> None:
    dataset, provenance, corpus = _write_grounded_dataset(tmp_path, count=5)

    first_report = split_dataset(
        dataset,
        provenance,
        corpus,
        tmp_path / "first_train.jsonl",
        tmp_path / "first_eval.jsonl",
        tmp_path / "first_report.json",
        seed=42,
        minimum_examples=1,
        maximum_examples=50,
        maximum_template_share=1.0,
    )
    second_report = split_dataset(
        dataset,
        provenance,
        corpus,
        tmp_path / "second_train.jsonl",
        tmp_path / "second_eval.jsonl",
        tmp_path / "second_report.json",
        seed=42,
        minimum_examples=1,
        maximum_examples=50,
        maximum_template_share=1.0,
    )

    assert (first_report["train_examples"], first_report["eval_examples"]) == (4, 1)
    assert (tmp_path / "first_train.jsonl").read_bytes() == (
        tmp_path / "second_train.jsonl"
    ).read_bytes()
    assert (tmp_path / "first_eval.jsonl").read_bytes() == (
        tmp_path / "second_eval.jsonl"
    ).read_bytes()
    train_records = [
        json.loads(line)
        for line in (tmp_path / "first_train.jsonl").read_text().splitlines()
    ]
    train_provenance = [
        json.loads(line)
        for line in (tmp_path / "first_train_provenance.jsonl")
        .read_text()
        .splitlines()
    ]
    assert len(train_records) == len(train_provenance) == 4
    assert second_report["seed"] == 42
