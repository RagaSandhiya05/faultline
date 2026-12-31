"""Verifier router: picks the cheapest deterministic applicable check per claim.

Policy:
- arithmetic -> arithmetic_sympy (deterministic)
- unit       -> unit_pint (deterministic)
- code       -> sandboxed pytest + bandit (deterministic)
- citation   -> Crossref DOI resolution + rapidfuzz span matching (deterministic)
- reasoning  -> secondary model family re-derivation (non-deterministic; requires 2 agreeing checks for confirmed failure)
- If multiple checks disagree, return status="flag" and never mark as a proven failure.
"""

from __future__ import annotations

from typing import Any

from verifier.arithmetic import verify_arithmetic, verify_unit
from verifier.base import Verdict


def combine_verdicts(verdicts: list[Verdict]) -> Verdict:
    """Combine verdicts from multiple checks following the disagreement rule."""
    if not verdicts:
        return Verdict(
            status="flag",
            evidence="No applicable verifier ran.",
            check_name="router_none",
            deterministic=False,
        )

    if len(verdicts) == 1:
        v = verdicts[0]

        # Non-deterministic single check cannot confirm a failure alone
        if v.status == "fail" and not v.deterministic:
            return Verdict(
                status="flag",
                evidence=(
                    f"Single non-deterministic check flagged potential failure "
                    f"(unconfirmed): {v.evidence}"
                ),
                check_name=v.check_name,
                deterministic=False,
                extracted_value=v.extracted_value,
                expected_value=v.expected_value,
                metadata={
                    **v.metadata,
                    "unconfirmed_single_check": True,
                },
            )

        return v

    statuses = {v.status for v in verdicts}
    names = "+".join(v.check_name for v in verdicts)
    combined_evidence = " | ".join(
        f"[{v.check_name}: {v.status}] {v.evidence}"
        for v in verdicts
    )

    if len(statuses) > 1:
        return Verdict(
            status="flag",
            evidence=f"Verifiers disagreed; marked 'flag'. {combined_evidence}",
            check_name=names,
            deterministic=any(v.deterministic for v in verdicts),
            extracted_value=verdicts[0].extracted_value,
            expected_value=verdicts[0].expected_value,
            metadata={
                "disagreement": True,
                "sub_verdicts": [v.status for v in verdicts],
            },
        )

    only_status = next(iter(statuses))

    return Verdict(
        status=only_status,
        evidence=combined_evidence,
        check_name=names,
        deterministic=any(v.deterministic for v in verdicts),
        extracted_value=verdicts[0].extracted_value,
        expected_value=verdicts[0].expected_value,
    )


def verify_claim(
    *,
    category: str,
    model_output: str,
    expected: str,
    prompt: str = "",
    context: dict[str, Any] | None = None,
    secondary_client: Any | None = None,
) -> Verdict:
    """Route a claim to the cheapest applicable verifier based on category."""
    ctx = context or {}

    if category == "arithmetic":
        return verify_arithmetic(model_output, expected)

    if category == "unit":
        return verify_unit(
            model_output,
            expected,
            conversion_spec=ctx.get("conversion_spec"),
        )

    if category == "code":
        from verifier.code_check import verify_code

        return verify_code(
            model_output,
            test_code=str(ctx.get("test_code", "")),
            timeout_seconds=int(ctx.get("code_timeout_seconds", 5)),
        )

    if category == "citation":
        from verifier.citation_check import verify_citation

        return verify_citation(
            model_output,
            doi=ctx.get("doi"),
            quoted_span=ctx.get("quoted_span"),
            source_text=ctx.get("source_text"),
        )

    if category in (
        "false_presupposition",
        "entity_swap",
        "negation",
        "cross_lingual",
        "reasoning",
    ):
        from verifier.reasoning import verify_reasoning

        v = verify_reasoning(
            prompt=prompt,
            model_output=model_output,
            expected=expected,
            secondary_client=secondary_client,
        )

        return combine_verdicts([v])

    # Fallback: try arithmetic if expected looks numeric
    return verify_arithmetic(model_output, expected)
