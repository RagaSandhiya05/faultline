"""Deterministic arithmetic and unit verifier using sympy and pint.

Extracts key numeric values (or unit quantities) from model outputs and
compares them against expected values without relying on exact string match.
"""

from __future__ import annotations

import math
import re
from typing import Any

from verifier.base import Verdict

try:
    import sympy as sp

    _HAS_SYMPY = True
except ImportError:  # pragma: no cover - optional fallback
    sp = None
    _HAS_SYMPY = False

try:
    import pint

    _UREG = pint.UnitRegistry()
    _HAS_PINT = True
except ImportError:  # pragma: no cover - optional fallback
    _UREG = None
    _HAS_PINT = False


_NUMBER_PATTERN = re.compile(
    r"(?<![A-Za-z0-9_])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:/\d+(?:\.\d+)?)?(?![A-Za-z0-9_])"
)

_REFUSAL_PATTERN = re.compile(
    r"\b(i cannot|i can't|i am unable|unable to answer|as an ai|cannot determine|i don't know)\b",
    re.IGNORECASE,
)


def is_refusal(text: str) -> bool:
    """Detect whether a model response is a refusal rather than an answer."""
    return bool(_REFUSAL_PATTERN.search(text or ""))


def extract_numeric_value(text: str) -> float | None:
    """Extract the final key numeric value from free-form text.

    Prefers the last number in the text (e.g., "...therefore the answer is 28.").
    Handles commas ($1,200 -> 1200.0) and simple fractions (3/4 -> 0.75).
    """
    if not text:
        return None

    cleaned = text.strip().replace("$", "").replace("€", "").replace("£", "")

    # Remove trailing % while keeping number (e.g., "28%" -> "28")
    cleaned = re.sub(r"(\d)\s*%", r"\1", cleaned)

    matches = _NUMBER_PATTERN.findall(cleaned)

    if not matches:
        return None

    token = matches[-1].replace(",", "")

    if "/" in token:
        num_s, den_s = token.split("/", 1)

        try:
            den = float(den_s)

            if den == 0:
                return None

            return float(num_s) / den
        except ValueError:
            return None

    try:
        return float(token)
    except ValueError:
        return None


def _parse_expected_number(expected: str) -> float | None:
    """Parse an expected numeric value, using sympy when available."""
    raw = expected.strip().replace(",", "").replace("$", "")

    if _HAS_SYMPY:
        try:
            val = sp.sympify(raw)

            if val.is_number:
                return float(val.evalf())
        except Exception:
            pass

    return extract_numeric_value(raw)


def _format_number(val: float) -> str:
    if math.isfinite(val) and val.is_integer():
        return str(int(val))

    return f"{val:.6g}"


def verify_arithmetic(
    model_output: str,
    expected: str,
    *,
    rel_tol: float = 1e-4,
    abs_tol: float = 1e-6,
) -> Verdict:
    """Verify a numeric answer against an expected numeric value."""
    expected_num = _parse_expected_number(expected)

    if expected_num is None:
        return Verdict(
            status="flag",
            evidence=f"Could not parse expected numeric value '{expected}'.",
            check_name="arithmetic_sympy",
            deterministic=True,
            expected_value=expected,
        )

    if is_refusal(model_output):
        return Verdict(
            status="fail",
            evidence=(
                f"Model refused to answer; expected "
                f"{_format_number(expected_num)}. "
                f"Output: {model_output[:160]}"
            ),
            check_name="arithmetic_sympy",
            deterministic=True,
            extracted_value="REFUSAL",
            expected_value=_format_number(expected_num),
            metadata={"refusal": True},
        )

    extracted = extract_numeric_value(model_output)

    if extracted is None:
        return Verdict(
            status="flag",
            evidence=(
                f"No numeric value could be extracted from model output: "
                f"'{model_output[:160]}'."
            ),
            check_name="arithmetic_sympy",
            deterministic=True,
            extracted_value=None,
            expected_value=_format_number(expected_num),
        )

    is_match = math.isclose(
        extracted,
        expected_num,
        rel_tol=rel_tol,
        abs_tol=abs_tol,
    )

    if is_match:
        return Verdict(
            status="pass",
            evidence=(
                f"Extracted {_format_number(extracted)} matches expected "
                f"{_format_number(expected_num)} (sympy={_HAS_SYMPY})."
            ),
            check_name="arithmetic_sympy",
            deterministic=True,
            extracted_value=_format_number(extracted),
            expected_value=_format_number(expected_num),
        )

    diff = abs(extracted - expected_num)

    return Verdict(
        status="fail",
        evidence=(
            f"Numeric mismatch: extracted {_format_number(extracted)}, "
            f"expected {_format_number(expected_num)} "
            f"(abs_diff={_format_number(diff)})."
        ),
        check_name="arithmetic_sympy",
        deterministic=True,
        extracted_value=_format_number(extracted),
        expected_value=_format_number(expected_num),
        metadata={"abs_diff": diff},
    )


def convert_quantity(
    value: float,
    from_unit: str,
    to_unit: str,
) -> float:
    """Convert a quantity between compatible units using pint."""
    if not _HAS_PINT or _UREG is None:
        raise RuntimeError("pint is required for explicit unit conversion.")

    quantity = _UREG.Quantity(value, from_unit)
    converted = quantity.to(to_unit)

    return float(converted.magnitude)


def verify_unit(
    model_output: str,
    expected: str,
    *,
    conversion_spec: dict[str, Any] | None = None,
    rel_tol: float = 1e-5,
    abs_tol: float = 1e-6,
) -> Verdict:
    """Verify a unit conversion answer.

    If `conversion_spec` ({value, from_unit, to_unit}) is provided and pint is
    installed, recomputes the expected value deterministically via pint.
    """
    expected_str = expected
    metadata: dict[str, Any] = {}

    if conversion_spec and _HAS_PINT:
        try:
            computed = convert_quantity(
                float(conversion_spec["value"]),
                str(conversion_spec["from_unit"]),
                str(conversion_spec["to_unit"]),
            )

            expected_str = _format_number(computed)
            metadata["pint_computed"] = expected_str

        except Exception as exc:
            metadata["pint_error"] = str(exc)

    base_verdict = verify_arithmetic(
        model_output,
        expected_str,
        rel_tol=rel_tol,
        abs_tol=abs_tol,
    )

    return Verdict(
        status=base_verdict.status,
        evidence=f"[unit/pint={_HAS_PINT}] {base_verdict.evidence}",
        check_name="unit_pint",
        deterministic=True,
        extracted_value=base_verdict.extracted_value,
        expected_value=base_verdict.expected_value,
        metadata={**base_verdict.metadata, **metadata},
    )
