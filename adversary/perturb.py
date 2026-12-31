"""Applies perturbation templates to produce minimal pairs."""

from __future__ import annotations

from dataclasses import dataclass

from adversary.templates import (
    TEMPLATES,
    PerturbationTemplate,
    get_templates_for_category,
)


@dataclass(frozen=True)
class MinimalPair:
    id: str
    category: str
    template_name: str
    base_prompt: str
    perturbed_prompt: str
    expected_base: str
    expected_perturbed: str
    notes: str


def apply_template(
    *,
    item_id: str,
    base_prompt: str,
    expected: str,
    template_name: str,
) -> MinimalPair:
    """Apply a single named perturbation template to produce a minimal pair."""

    if template_name not in TEMPLATES:
        raise ValueError(
            f"Unknown template '{template_name}'. Available: {sorted(TEMPLATES)}"
        )

    tpl: PerturbationTemplate = TEMPLATES[template_name]
    perturbed = tpl.apply(base_prompt)

    return MinimalPair(
        id=f"{item_id}__{tpl.name}",
        category=tpl.category,
        template_name=tpl.name,
        base_prompt=base_prompt,
        perturbed_prompt=perturbed,
        expected_base=expected,
        expected_perturbed=expected,
        notes=tpl.description,
    )


def generate_pairs(
    *,
    item_id: str,
    category: str,
    base_prompt: str,
    expected: str,
    limit: int | None = None,
) -> list[MinimalPair]:
    """Generate minimal pairs for all templates belonging to the given category."""

    templates = get_templates_for_category(category)

    if limit is not None:
        templates = templates[:limit]

    return [
        apply_template(
            item_id=item_id,
            base_prompt=base_prompt,
            expected=expected,
            template_name=tpl.name,
        )
        for tpl in templates
    ]
