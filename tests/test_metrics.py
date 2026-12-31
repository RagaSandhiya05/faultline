"""Tests for FaultLine metrics (catch rate, false-positive rate, break rate)."""

from eval.metrics import (
    compute_break_rates,
    evaluate_verifier_calibration,
    format_rate,
    plant_error_samples_from_clean,
)


def test_format_rate_marks_insufficient_sample():
    small = format_rate(2, 10)
    assert small["sufficient_sample"] is False
    assert "insufficient sample" in small["display"]
    assert "2/10" in small["display"]

    enough = format_rate(4, 20)
    assert enough["sufficient_sample"] is True
    assert "insufficient sample" not in enough["display"]
    assert "4/20" in enough["display"]


def test_compute_break_rates_filters_by_base_correct():
    rows = [
        {
            "category": "arithmetic",
            "base_verdict_status": "pass",
            "is_confirmed_break": True,
            "is_flagged": False,
            "is_refusal": False,
        },
        {
            "category": "arithmetic",
            "base_verdict_status": "pass",
            "is_confirmed_break": False,
            "is_flagged": False,
            "is_refusal": False,
        },
        {
            "category": "arithmetic",
            "base_verdict_status": "fail",
            "is_confirmed_break": True,
            "is_flagged": False,
            "is_refusal": False,
        },
        {
            "category": "unit",
            "base_verdict_status": "pass",
            "is_confirmed_break": True,
            "is_flagged": False,
            "is_refusal": True,
        },
    ]

    metrics = compute_break_rates(rows)

    assert metrics["overall"]["base_correct"] == 3
    assert metrics["overall"]["confirmed_breaks"] == 2
    assert metrics["overall"]["refusals"] == 1
    assert metrics["by_category"]["arithmetic"]["base_correct"] == 2
    assert metrics["by_category"]["arithmetic"]["confirmed_breaks"] == 1
    assert metrics["by_category"]["unit"]["break_rate"]["rate"] == 1.0


def test_verifier_calibration_catch_and_fp_rates():
    clean_items = [
        {
            "category": "arithmetic",
            "expected_base": "28",
            "base_output": "28",
            "base_verdict_status": "pass",
        },
        {
            "category": "unit",
            "expected_base": "5000",
            "base_output": "5000",
            "base_verdict_status": "pass",
        },
    ]

    samples = plant_error_samples_from_clean(clean_items)
    assert len(samples) == 4

    cal = evaluate_verifier_calibration(samples)
    assert cal["catch_rate"]["rate"] == 1.0
    assert cal["false_positive_rate"]["rate"] == 0.0
