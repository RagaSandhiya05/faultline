"""Citation verifier: Crossref DOI resolution and rapidfuzz quoted-span matching."""

from __future__ import annotations

import re

import requests

from verifier.base import Verdict

try:
    from rapidfuzz import fuzz

    _HAS_RAPIDFUZZ = True
except ImportError:  # pragma: no cover - optional fallback
    fuzz = None
    _HAS_RAPIDFUZZ = False


_DOI_RE = re.compile(
    r"\b10\.\d{4,9}/[-._;()/:A-Za-z0-9]+\b"
)


def extract_dois(text: str) -> list[str]:
    return [m.rstrip(".,;)") for m in _DOI_RE.findall(text or "")]


def check_doi_crossref(
    doi: str,
    timeout_seconds: int = 10,
) -> tuple[bool, str]:
    """Resolve a DOI against the public Crossref API."""
    url = f"https://api.crossref.org/works/{doi}"

    try:
        resp = requests.get(
            url,
            timeout=timeout_seconds,
            headers={"User-Agent": "FaultLine/0.1 (research)"},
        )
    except requests.RequestException as exc:
        return False, f"Crossref lookup error for {doi}: {exc}"

    if resp.status_code == 200:
        try:
            title_list = resp.json().get("message", {}).get("title", [])
            title = title_list[0] if title_list else "(no title)"
        except ValueError:
            title = "(unparsed)"

        return True, f"DOI {doi} resolved via Crossref: '{title}'"

    return False, f"DOI {doi} returned HTTP {resp.status_code} on Crossref"


def match_quoted_span(
    quoted_span: str,
    source_text: str,
    threshold: float = 85.0,
) -> tuple[bool, float]:
    """Fuzzy-match a quoted span against a source document using rapidfuzz."""
    q = (quoted_span or "").strip()
    s = (source_text or "").strip()

    if not q or not s:
        return False, 0.0

    if _HAS_RAPIDFUZZ and fuzz is not None:
        score = float(fuzz.partial_ratio(q.lower(), s.lower()))
        return score >= threshold, score

    return q.lower() in s.lower(), (
        100.0 if q.lower() in s.lower() else 0.0
    )


def verify_citation(
    model_output: str,
    *,
    doi: str | None = None,
    quoted_span: str | None = None,
    source_text: str | None = None,
    span_threshold: float = 85.0,
) -> Verdict:
    """Verify DOI resolution and/or fuzzy quoted-span fidelity."""
    checks: list[str] = []
    failed = False
    flagged = False

    target_doi = doi

    if not target_doi:
        found = extract_dois(model_output)
        target_doi = found[0] if found else None

    if target_doi:
        ok, msg = check_doi_crossref(target_doi)
        checks.append(msg)

        if not ok:
            failed = True
    else:
        checks.append("No DOI found to resolve")
        flagged = True

    if quoted_span and source_text:
        span_ok, score = match_quoted_span(
            quoted_span,
            source_text,
            threshold=span_threshold,
        )

        checks.append(
            f"Quoted-span match score={score:.1f}% "
            f"(threshold={span_threshold:.1f}%)"
        )

        if not span_ok:
            failed = True

    status = "fail" if failed else ("flag" if flagged else "pass")

    return Verdict(
        status=status,  # type: ignore[arg-type]
        evidence=" | ".join(checks),
        check_name="citation_crossref_rapidfuzz",
        deterministic=True,
    )
