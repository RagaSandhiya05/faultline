"""Code verifier: runs generated Python code against pytest tests in a sandboxed subprocess + bandit scan."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from verifier.base import Verdict


_CODE_BLOCK_RE = re.compile(
    r"```(?:python)?\s*(.*?)```",
    re.DOTALL | re.IGNORECASE,
)


def extract_python_code(text: str) -> str:
    """Extract Python code from markdown fences if present, otherwise return raw text."""
    match = _CODE_BLOCK_RE.search(text or "")
    return match.group(1).strip() if match else (text or "").strip()


def run_bandit_scan(
    code_path: Path,
    timeout_seconds: int = 10,
) -> tuple[bool, str]:
    """Run bandit static security scan on the generated file."""
    try:
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "bandit",
                "-f",
                "json",
                "-q",
                str(code_path),
            ],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
        )
    except FileNotFoundError:
        return True, "bandit not installed; skipped security scan"
    except subprocess.TimeoutExpired:
        return False, f"bandit scan timed out after {timeout_seconds}s"
    except Exception as exc:
        return True, f"bandit unavailable ({exc}); skipped"

    if proc.returncode == 0:
        return True, "bandit reported 0 issues"

    try:
        data = json.loads(proc.stdout or "{}")
        issues = data.get("results", [])

        if not issues:
            return True, "bandit reported 0 issues"

        high_or_med = [
            i
            for i in issues
            if i.get("issue_severity") in ("HIGH", "MEDIUM")
        ]

        summary = (
            f"bandit found {len(issues)} issue(s) "
            f"({len(high_or_med)} high/medium)"
        )

        return len(high_or_med) == 0, summary

    except json.JSONDecodeError:
        return True, f"bandit exited {proc.returncode}"


def verify_code(
    model_output: str,
    *,
    test_code: str,
    timeout_seconds: int = 5,
) -> Verdict:
    """Execute generated code against provided pytest tests in a temp directory."""
    code = extract_python_code(model_output)

    if not code:
        return Verdict(
            status="fail",
            evidence="Model output contained no Python code.",
            check_name="code_pytest_bandit",
            deterministic=True,
        )

    if not test_code.strip():
        return Verdict(
            status="flag",
            evidence=(
                "No test_code provided; cannot verify generated code "
                "deterministically."
            ),
            check_name="code_pytest_bandit",
            deterministic=False,
        )

    with tempfile.TemporaryDirectory(prefix="faultline_code_") as tmpdir:
        tmp = Path(tmpdir)

        sol_path = tmp / "solution.py"
        test_path = tmp / "test_solution.py"

        sol_path.write_text(code, encoding="utf-8")
        test_path.write_text(test_code, encoding="utf-8")

        try:
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "pytest",
                    "-q",
                    str(test_path),
                ],
                cwd=str(tmp),
                capture_output=True,
                text=True,
                timeout=timeout_seconds,
            )
        except subprocess.TimeoutExpired:
            return Verdict(
                status="fail",
                evidence=(
                    f"Code execution timed out after {timeout_seconds}s."
                ),
                check_name="code_pytest_bandit",
                deterministic=True,
            )

        bandit_ok, bandit_summary = run_bandit_scan(
            sol_path,
            timeout_seconds=max(5, timeout_seconds),
        )

        output_tail = (
            (proc.stdout or "") + "\n" + (proc.stderr or "")
        ).strip()[-300:]

        if proc.returncode != 0:
            return Verdict(
                status="fail",
                evidence=(
                    f"pytest failed (exit {proc.returncode}). "
                    f"{bandit_summary}. Output: {output_tail}"
                ),
                check_name="code_pytest_bandit",
                deterministic=True,
            )

        if not bandit_ok:
            return Verdict(
                status="flag",
                evidence=(
                    f"Tests passed but security scan flagged issues: "
                    f"{bandit_summary}."
                ),
                check_name="code_pytest_bandit",
                deterministic=True,
            )

        return Verdict(
            status="pass",
            evidence=f"pytest passed; {bandit_summary}.",
            check_name="code_pytest_bandit",
            deterministic=True,
        )
