"""Tests for deterministic arithmetic and unit verifier."""

from verifier.arithmetic import (
    extract_numeric_value,
    is_refusal,
    verify_arithmetic,
    verify_unit,
)


def test_extract_numeric_value_handles_formats():
    assert extract_numeric_value("28") == 28.0
    assert extract_numeric_value("The final answer is $1,250.50.") == 1250.5
    assert extract_numeric_value("First 10, then 20, so 30.") == 30.0
    assert extract_numeric_value("3/4") == 0.75
    assert extract_numeric_value("42%") == 42.0
    assert extract_numeric_value("No numbers here") is None


def test_verify_arithmetic_pass_and_fail():
    v_pass = verify_arithmetic("The answer is 28.", "28")
    assert v_pass.status == "pass"
    assert v_pass.deterministic is True
    assert v_pass.check_name == "arithmetic_sympy"

    v_fail = verify_arithmetic("The answer is 29.", "28")
    assert v_fail.status == "fail"
    assert "mismatch" in v_fail.evidence.lower()
    assert v_fail.extracted_value == "29"
    assert v_fail.expected_value == "28"


def test_verify_arithmetic_flags_unparseable():
    v_flag = verify_arithmetic("Blue sky", "28")
    assert v_flag.status == "flag"


def test_verify_arithmetic_detects_refusal():
    assert is_refusal("I'm sorry, I cannot determine that value.")

    v = verify_arithmetic("I cannot answer that question.", "42")
    assert v.status == "fail"
    assert v.metadata.get("refusal") is True


def test_verify_unit_basic():
    v_ok = verify_unit("5000", "5000")
    assert v_ok.status == "pass"
    assert v_ok.check_name == "unit_pint"

    v_bad = verify_unit("500", "5000")
    assert v_bad.status == "fail"
