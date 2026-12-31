"""Second-model family reasoning verifier.

Used only when no cheaper deterministic check applies. Because it relies on a
second LLM, its verdict is marked deterministic=False; the router downgrades a
single-model disagreement to 'flag' rather than confirming a proven failure.
"""

from __future__ import annotations

from typing import Any

from target.client import TargetUnavailableError
from verifier.base import Verdict


def verify_reasoning(
    *,
    prompt: str,
    model_output: str,
    expected: str,
    secondary_client: Any | None = None,
) -> Verdict:
    """Ask a second model family to independently re-derive and judge correctness."""
    if secondary_client is None or not secondary_client.is_configured():
        return Verdict(
            status="flag",
            evidence=(
                "Secondary verifier model is not configured (set SECONDARY_API_KEY). "
                "Cannot re-derive reasoning independently."
            ),
            check_name="reasoning_secondary_llm",
            deterministic=False,
            expected_value=expected,
        )

    judge_prompt = (
        "You are an independent strict verifier. Compare the candidate answer to the expected "
        "answer for the question below. Respond on the first line with exactly PASS or FAIL, "
        "followed by a concise one-sentence justification.\n\n"
        f"Question: {prompt}\n"
        f"Expected answer: {expected}\n"
        f"Candidate answer: {model_output}\n"
    )

    try:
        resp = secondary_client.query(judge_prompt)
    except TargetUnavailableError as exc:
        return Verdict(
            status="flag",
            evidence=f"Secondary model unavailable: {exc}",
            check_name="reasoning_secondary_llm",
            deterministic=False,
            expected_value=expected,
        )

    first_line = (
        resp.text.splitlines()[0] if resp.text else ""
    ).strip().upper()

    if first_line.startswith("PASS"):
        status = "pass"
    elif first_line.startswith("FAIL"):
        status = "fail"
    else:
        status = "flag"

    return Verdict(
        status=status,  # type: ignore[arg-type]
        evidence=f"[{resp.provider}/{resp.model_version}] {resp.text[:300]}",
        check_name="reasoning_secondary_llm",
        deterministic=False,
        expected_value=expected,
    )
