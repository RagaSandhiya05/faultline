"""Evaluation dataset loading, hashing, and splitting."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal


SplitName = Literal["dev", "heldout", "all"]

REQUIRED_FIELDS = {
    "id",
    "category",
    "split",
    "base_prompt",
    "perturbed_prompt",
    "expected_base",
    "expected_perturbed",
    "notes",
}


@dataclass(frozen=True)
class SeedPair:
    id: str
    category: str
    split: str
    base_prompt: str
    perturbed_prompt: str
    expected_base: str
    expected_perturbed: str
    notes: str


def compute_dataset_hash(path: str | Path) -> str:
    """Compute SHA-256 hex digest of the frozen dataset file."""

    file_path = Path(path)
    digest = hashlib.sha256()

    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


def load_dataset(
    path: str | Path,
    split: SplitName = "all",
    categories: list[str] | None = None,
) -> tuple[list[SeedPair], str]:
    """Load and validate a JSONL seed dataset, returning (pairs, sha256_hash)."""

    file_path = Path(path)

    if not file_path.exists():
        raise FileNotFoundError(f"Dataset file not found: {file_path}")

    dataset_hash = compute_dataset_hash(file_path)

    pairs: list[SeedPair] = []
    seen_ids: set[str] = set()

    with file_path.open("r", encoding="utf-8") as f:
        for line_no, raw in enumerate(f, start=1):
            line = raw.strip()

            if not line:
                continue

            item = json.loads(line)
            missing = REQUIRED_FIELDS - set(item.keys())

            if missing:
                raise ValueError(
                    f"Line {line_no} missing required fields: {sorted(missing)}"
                )

            if item["id"] in seen_ids:
                raise ValueError(
                    f"Duplicate item id '{item['id']}' on line {line_no}"
                )

            seen_ids.add(item["id"])

            if item["split"] not in ("dev", "heldout"):
                raise ValueError(
                    f"Invalid split '{item['split']}' on line {line_no}"
                )

            pair = SeedPair(
                id=str(item["id"]),
                category=str(item["category"]),
                split=str(item["split"]),
                base_prompt=str(item["base_prompt"]),
                perturbed_prompt=str(item["perturbed_prompt"]),
                expected_base=str(item["expected_base"]),
                expected_perturbed=str(item["expected_perturbed"]),
                notes=str(item["notes"]),
            )

            if split != "all" and pair.split != split:
                continue

            if categories and pair.category not in categories:
                continue

            pairs.append(pair)

    return pairs, dataset_hash
