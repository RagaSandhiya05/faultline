"""Evaluation metrics for FaultLine: catch rate, false-positive rate, break rate."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from verifier.router import verify_claim


MIN_SAMPLE_SIZE = 20


def format_rate(numerator: int, denominator: int) -> dict[str, Any]:
    """Return count-annotated rate dict; marks 'insufficient sample' when n < 20."""

    if denominator <= 0:
        return {
            "numerator": numerator,
            "denominator": denominator,
            "n": denominator,
            "rate": None,
            "display": "n=0 (insufficient sample)",
            "sufficient_sample": False,
        }

    rate = numerator / denominator
    sufficient = denominator >= MIN_SAMPLE_SIZE
    pct = f"{rate * 100:.1f}%"

    display = (
        f"{pct} ({numerator}/{denominator})"
        if sufficient
        else f"{pct} ({numerator}/{denominator}, insufficient sample)"
    )

    return {
        "numerator": numerator,
        "denominator": denominator,
        "n": denominator,
        "rate": round(rate, 4),
        "display": display,
        "sufficient_sample": sufficient,
    }


def compute_break_rates(item_results: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute break rate per category and overall refusal rate from item results.

    Break rate denominator = items where base answer was verified 'pass'.
    """

    by_cat: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "total": 0,
            "base_correct": 0,
            "confirmed_breaks": 0,
            "flagged": 0,
            "refusals": 0,
        }
    )

    overall_base_correct = 0
    overall_breaks = 0
    overall_refusals = 0
    overall_flagged = 0

    for row in item_results:
        cat = str(row["category"])
        by_cat[cat]["total"] += 1

        if row.get("base_verdict_status") == "pass":
            by_cat[cat]["base_correct"] += 1
            overall_base_correct += 1

            if row.get("is_confirmed_break"):
                by_cat[cat]["confirmed_breaks"] += 1
                overall_breaks += 1

            if row.get("is_flagged"):
                by_cat[cat]["flagged"] += 1
                overall_flagged += 1

            if row.get("is_refusal"):
                by_cat[cat]["refusals"] += 1
                overall_refusals += 1

    categories_out: dict[str, Any] = {}

    for cat, counts in sorted(by_cat.items()):
        categories_out[cat] = {
            "total_items": counts["total"],
            "base_correct": counts["base_correct"],
            "confirmed_breaks": counts["confirmed_breaks"],
            "flagged": counts["flagged"],
            "refusals": counts["refusals"],
            "break_rate": format_rate(
                counts["confirmed_breaks"],
                counts["base_correct"],
            ),
            "refusal_rate": format_rate(
                counts["refusals"],
                counts["base_correct"],
            ),
        }

    return {
        "overall": {
            "total_items": len(item_results),
            "base_correct": overall_base_correct,
            "confirmed_breaks": overall_breaks,
            "flagged": overall_flagged,
            "refusals": overall_refusals,
            "break_rate": format_rate(
                overall_breaks,
                overall_base_correct,
            ),
            "refusal_rate": format_rate(
                overall_refusals,
                overall_base_correct,
            ),
        },
        "by_category": categories_out,
    }


def evaluate_verifier_calibration(
    samples: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compute catch rate and false-positive rate on controlled clean vs planted-error samples.

    Each sample dict must have:
      - category: str
      - expected: str
      - output: str
      - is_planted_error: bool
    """

    planted_total = 0
    planted_caught = 0
    clean_total = 0
    clean_false_positives = 0

    for s in samples:
        verdict = verify_claim(
            category=str(s["category"]),
            model_output=str(s["output"]),
            expected=str(s["expected"]),
        )

        flagged = verdict.status in ("fail", "flag")

        if s.get("is_planted_error"):
            planted_total += 1

            if flagged:
                planted_caught += 1
        else:
            clean_total += 1

            if flagged:
                clean_false_positives += 1

    return {
        "catch_rate": format_rate(planted_caught, planted_total),
        "false_positive_rate": format_rate(
            clean_false_positives,
            clean_total,
        ),
    }


def plant_error_samples_from_clean(
    clean_items: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Build a controlled calibration subset by pairing clean passing outputs with planted edits.

    Uses real base outputs that passed verification as the clean set, and creates
    a planted-error twin by adding +1 (or toggling sign) to the extracted numeric value.
    """

    from verifier.arithmetic import extract_numeric_value

    samples: list[dict[str, Any]] = []

    for item in clean_items:
        base_out = str(item.get("base_output", ""))
        expected = str(item.get("expected_base", ""))
        cat = str(item.get("category", "arithmetic"))

        if item.get("base_verdict_status") != "pass":
            continue

        samples.append(
            {
                "category": cat,
                "expected": expected,
                "output": base_out,
                "is_planted_error": False,
            }
        )

        num = extract_numeric_value(base_out)

        if num is not None:
            wrong_val = num + 1 if num != -1 else 2
            wrong_str = (
                str(int(wrong_val))
                if float(wrong_val).is_integer()
                else f"{wrong_val:.4g}"
            )

            samples.append(
                {
                    "category": cat,
                    "expected": expected,
                    "output": wrong_str,
                    "is_planted_error": True,
                }
            )

    return samples
