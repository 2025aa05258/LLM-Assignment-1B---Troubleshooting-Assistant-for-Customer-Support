"""Create a reproducible fixed-seed train/evaluation split."""

from __future__ import annotations

import argparse
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from src.dataset.generate_dataset import _read_jsonl, _write_jsonl
from src.dataset.validate_dataset import validate_dataset


def split_dataset(
    dataset_path: Path,
    provenance_path: Path,
    corpus_directory: Path,
    train_path: Path,
    eval_path: Path,
    report_path: Path,
    seed: int = 42,
    train_ratio: float = 0.80,
    minimum_examples: int = 40,
    maximum_examples: int = 50,
    maximum_template_share: float = 0.20,
) -> dict[str, Any]:
    """Validate and split pairs and their provenance with a deterministic seed."""
    if not 0 < train_ratio < 1:
        raise ValueError("train_ratio must be strictly between 0 and 1")
    validate_dataset(
        dataset_path,
        provenance_path,
        corpus_directory,
        minimum_examples=minimum_examples,
        maximum_examples=maximum_examples,
        maximum_template_share=maximum_template_share,
    )
    dataset = _read_jsonl(dataset_path)
    provenance = _read_jsonl(provenance_path)
    if len(dataset) != len(provenance):
        raise ValueError("Dataset and provenance record counts must match")
    if len(dataset) < 2:
        raise ValueError("At least two examples are required to create both splits")

    indexes = list(range(len(dataset)))
    random.Random(seed).shuffle(indexes)
    train_count = round(len(dataset) * train_ratio)
    train_count = min(max(train_count, 1), len(dataset) - 1)
    train_indexes = indexes[:train_count]
    eval_indexes = indexes[train_count:]

    train_records = [dataset[index] for index in train_indexes]
    eval_records = [dataset[index] for index in eval_indexes]
    train_provenance = [provenance[index] for index in train_indexes]
    eval_provenance = [provenance[index] for index in eval_indexes]
    _write_jsonl(train_path, train_records)
    _write_jsonl(eval_path, eval_records)

    train_provenance_path = train_path.with_name(
        f"{train_path.stem}_provenance.jsonl"
    )
    eval_provenance_path = eval_path.with_name(
        f"{eval_path.stem}_provenance.jsonl"
    )
    _write_jsonl(train_provenance_path, train_provenance)
    _write_jsonl(eval_provenance_path, eval_provenance)

    report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "seed": seed,
        "train_ratio": train_ratio,
        "total_examples": len(dataset),
        "train_examples": len(train_records),
        "eval_examples": len(eval_records),
        "train_path": str(train_path),
        "eval_path": str(eval_path),
        "train_provenance_path": str(train_provenance_path),
        "eval_provenance_path": str(eval_provenance_path),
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
    parser.add_argument("--train", type=Path, default=Path("datasets/train.jsonl"))
    parser.add_argument("--eval", type=Path, default=Path("datasets/eval.jsonl"))
    parser.add_argument(
        "--report",
        type=Path,
        default=Path("reports/dataset_split_statistics.json"),
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--train-ratio", type=float, default=0.80)
    parser.add_argument("--minimum-examples", type=int, default=40)
    parser.add_argument("--maximum-examples", type=int, default=50)
    parser.add_argument("--maximum-template-share", type=float, default=0.20)
    return parser.parse_args()


def main() -> None:
    arguments = _parse_args()
    result = split_dataset(
        arguments.dataset,
        arguments.provenance,
        arguments.corpus_dir,
        arguments.train,
        arguments.eval,
        arguments.report,
        arguments.seed,
        arguments.train_ratio,
        arguments.minimum_examples,
        arguments.maximum_examples,
        arguments.maximum_template_share,
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
