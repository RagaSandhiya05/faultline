"""End-to-end FaultLine evaluation runner.

Usage:
    python -m eval.run --dataset data/seed_pairs.jsonl
    python -m eval.run --dataset data/seed_pairs.jsonl --split heldout --intervention self_check
"""

from __future__ import annotations

import argparse
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from config import get_settings
from eval.dataset import load_dataset
from eval.metrics import (
    compute_break_rates,
    evaluate_verifier_calibration,
    plant_error_samples_from_clean,
)
from ledger.cards import write_failure_card
from ledger.db import LedgerDB
from target.client import OpenAICompatibleClient, TargetUnavailableError
from verifier.router import verify_claim


INTERVENTIONS: dict[str, str] = {
    "self_check": (
        "Before giving your final answer, ignore irrelevant distractors, "
        "verify your calculation step by step privately, and then output only the final answer."
    ),
}


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _make_run_id() -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"run_{stamp}_{uuid.uuid4().hex[:8]}"


def run_evaluation(
    *,
    dataset_path: str | Path,
    split: str = "all",
    categories: list[str] | None = None,
    intervention: str | None = None,
    limit: int | None = None,
    notes: str | None = None,
    client: OpenAICompatibleClient | None = None,
    secondary_client: OpenAICompatibleClient | None = None,
    db_path: str | Path | None = None,
    cards_dir: str | Path | None = None,
) -> dict[str, Any]:
    """Run perturb -> query -> verify -> log -> metrics end-to-end."""

    settings = get_settings()

    pairs, dataset_hash = load_dataset(
        dataset_path,
        split=split,
        categories=categories,
    )  # type: ignore[arg-type]

    if limit is not None:
        pairs = pairs[:limit]

    if not pairs:
        raise ValueError(
            f"No dataset items matched split={split!r}, categories={categories!r}"
        )

    system_prompt: str | None = None

    if intervention:
        if intervention not in INTERVENTIONS:
            raise ValueError(
                f"Unknown intervention {intervention!r}. "
                f"Choose from: {sorted(INTERVENTIONS)}"
            )

        system_prompt = INTERVENTIONS[intervention]

    target = client or OpenAICompatibleClient(
        provider=settings.target_provider,
        base_url=settings.target_base_url,
        api_key=settings.target_api_key,
        model=settings.target_model,
        temperature=settings.temperature,
        seed=settings.seed,
        timeout_seconds=settings.timeout_seconds,
    )

    if not target.is_configured():
        raise TargetUnavailableError(
            f"Target model '{target.model}' (provider='{target.provider}') is not configured. "
            "Set TARGET_API_KEY (and optionally TARGET_BASE_URL / TARGET_MODEL) in your environment. "
            "FaultLine refuses to fabricate results."
        )

    secondary = secondary_client

    if (
        secondary is None
        and settings.secondary_api_key
        and not settings.secondary_api_key.startswith("your_")
    ):
        secondary = OpenAICompatibleClient(
            provider=settings.secondary_provider,
            base_url=settings.secondary_base_url,
            api_key=settings.secondary_api_key,
            model=settings.secondary_model,
            temperature=0.0,
            seed=settings.seed,
            timeout_seconds=settings.timeout_seconds,
        )

    db = LedgerDB(db_path or settings.db_path)
    out_cards_dir = Path(cards_dir or settings.cards_dir)

    run_id = _make_run_id()
    run_timestamp = _utc_now_iso()

    # Probe target on the first item's base prompt to capture exact model_version before logging the run.
    first_resp = target.query(
        pairs[0].base_prompt,
        system_prompt=system_prompt,
    )

    db.create_run(
        run_id=run_id,
        timestamp=run_timestamp,
        model_name=first_resp.model_name,
        model_version=first_resp.model_version,
        provider=first_resp.provider,
        temperature=first_resp.temperature,
        seed=first_resp.seed,
        dataset_path=str(dataset_path),
        dataset_hash=dataset_hash,
        split=split,
        intervention=intervention,
        notes=notes,
    )

    item_results: list[dict[str, Any]] = []
    cards_created: list[dict[str, Any]] = []

    for idx, pair in enumerate(pairs):
        base_resp = (
            first_resp
            if idx == 0
            else target.query(
                pair.base_prompt,
                system_prompt=system_prompt,
            )
        )

        base_verdict = verify_claim(
            category=pair.category,
            model_output=base_resp.text,
            expected=pair.expected_base,
            prompt=pair.base_prompt,
            secondary_client=secondary,
        )

        row: dict[str, Any] = {
            "run_id": run_id,
            "item_id": pair.id,
            "category": pair.category,
            "split": pair.split,
            "base_prompt": pair.base_prompt,
            "perturbed_prompt": pair.perturbed_prompt,
            "base_output": base_resp.text,
            "perturbed_output": None,
            "expected_base": pair.expected_base,
            "expected_perturbed": pair.expected_perturbed,
            "base_verdict_status": base_verdict.status,
            "base_verdict_evidence": base_verdict.evidence,
            "perturbed_verdict_status": None,
            "perturbed_verdict_evidence": None,
            "verifier_name": base_verdict.check_name,
            "is_refusal": False,
            "is_confirmed_break": False,
            "is_flagged": False,
            "timestamp": base_resp.timestamp,
        }

        # Filter: only test perturbed prompt when target answered base prompt correctly.
        if base_verdict.status == "pass":
            pert_resp = target.query(
                pair.perturbed_prompt,
                system_prompt=system_prompt,
            )

            pert_verdict = verify_claim(
                category=pair.category,
                model_output=pert_resp.text,
                expected=pair.expected_perturbed,
                prompt=pair.perturbed_prompt,
                secondary_client=secondary,
            )

            row["perturbed_output"] = pert_resp.text
            row["perturbed_verdict_status"] = pert_verdict.status
            row["perturbed_verdict_evidence"] = pert_verdict.evidence
            row["verifier_name"] = pert_verdict.check_name
            row["is_refusal"] = bool(
                pert_verdict.metadata.get("refusal", False)
            )
            row["is_confirmed_break"] = pert_verdict.status == "fail"
            row["is_flagged"] = pert_verdict.status == "flag"
            row["timestamp"] = pert_resp.timestamp

            if pert_verdict.status == "fail":
                card_id = f"{run_id}__{pair.id}"

                card: dict[str, Any] = {
                    "card_id": card_id,
                    "run_id": run_id,
                    "item_id": pair.id,
                    "category": pair.category,
                    "model_name": pert_resp.model_name,
                    "model_version": pert_resp.model_version,
                    "temperature": pert_resp.temperature,
                    "seed": pert_resp.seed,
                    "timestamp": pert_resp.timestamp,
                    "dataset_hash": dataset_hash,
                    "base_prompt": pair.base_prompt,
                    "perturbed_prompt": pair.perturbed_prompt,
                    "model_output": pert_resp.text,
                    "expected_value": pair.expected_perturbed,
                    "verifier_name": pert_verdict.check_name,
                    "evidence": pert_verdict.evidence,
                    "status": pert_verdict.status,
                    "notes": pair.notes,
                }

                json_path, md_path = write_failure_card(
                    card,
                    out_cards_dir,
                )

                card["json_path"] = json_path
                card["md_path"] = md_path

                db.insert_failure_card(card)
                cards_created.append(card)

        db.insert_item_result(row)
        item_results.append(row)

    break_metrics = compute_break_rates(item_results)
    calibration_samples = plant_error_samples_from_clean(item_results)
    calibration_metrics = evaluate_verifier_calibration(calibration_samples)

    metrics = {
        "run_id": run_id,
        "dataset_hash": dataset_hash,
        "split": split,
        "intervention": intervention,
        "model_name": first_resp.model_name,
        "model_version": first_resp.model_version,
        "temperature": first_resp.temperature,
        "seed": first_resp.seed,
        "cards_created": len(cards_created),
        "verifier_calibration": calibration_metrics,
        **break_metrics,
    }

    db.save_run_metrics(run_id, metrics)

    return metrics


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run FaultLine end-to-end evaluation."
    )

    parser.add_argument(
        "--dataset",
        default="data/seed_pairs.jsonl",
        help="Path to frozen JSONL dataset.",
    )
    parser.add_argument(
        "--split",
        default="all",
        choices=["all", "dev", "heldout"],
        help="Dataset split.",
    )
    parser.add_argument(
        "--category",
        action="append",
        dest="categories",
        help="Filter category (repeatable).",
    )
    parser.add_argument(
        "--intervention",
        choices=sorted(INTERVENTIONS),
        default=None,
        help="Single intervention to test.",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Optional cap on number of items.",
    )
    parser.add_argument(
        "--notes",
        default=None,
        help="Optional note stored with the run.",
    )

    args = parser.parse_args()

    try:
        metrics = run_evaluation(
            dataset_path=args.dataset,
            split=args.split,
            categories=args.categories,
            intervention=args.intervention,
            limit=args.limit,
            notes=args.notes,
        )

    except TargetUnavailableError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    print(json.dumps(metrics, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
