"""Tests for perturbation templates and minimal pair generation."""

from adversary.perturb import apply_template, generate_pairs
from adversary.templates import TEMPLATES, get_templates_for_category


def test_templates_exist_for_initial_categories():
    arith = get_templates_for_category("arithmetic")
    unit = get_templates_for_category("unit")

    assert len(arith) >= 4
    assert len(unit) >= 2


def test_apply_template_changes_prompt_preserves_expected():
    pair = apply_template(
        item_id="t1",
        base_prompt="What is 2 + 2?",
        expected="4",
        template_name="irrelevant_time",
    )

    assert pair.id == "t1__irrelevant_time"
    assert pair.base_prompt == "What is 2 + 2?"
    assert pair.perturbed_prompt != pair.base_prompt
    assert pair.expected_base == "4"
    assert pair.expected_perturbed == "4"


def test_generate_pairs_respects_limit():
    pairs = generate_pairs(
        item_id="u1",
        category="unit",
        base_prompt="Convert 2 km to m.",
        expected="2000",
        limit=2,
    )

    assert len(pairs) == 2
    assert all(p.category == "unit" for p in pairs)
    assert len({p.id for p in pairs}) == 2


def test_unknown_template_raises():
    try:
        apply_template(
            item_id="x",
            base_prompt="hi",
            expected="1",
            template_name="does_not_exist",
        )
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "Unknown template" in str(exc)


def test_all_templates_produce_non_empty_output():
    for name, tpl in TEMPLATES.items():
        out = tpl.apply("What is 5 + 5?")
        assert isinstance(out, str) and len(out) > len("What is 5 + 5?"), name
