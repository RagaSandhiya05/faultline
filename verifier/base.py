"""Verdict schema shared across all FaultLine verifiers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal


VerdictStatus = Literal["pass", "fail", "flag"]


@dataclass(frozen=True)
class Verdict:
    status: VerdictStatus
    evidence: str
    check_name: str
    deterministic: bool = False
    extracted_value: str | None = None
    expected_value: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.status not in ("pass", "fail", "flag"):
            raise ValueError(f"Invalid verdict status: {self.status!r}")
