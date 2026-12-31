"""FastAPI service exposing FaultLine runs, failure cards, and metrics."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field

from config import get_settings
from eval.run import run_evaluation
from ledger.db import LedgerDB
from target.client import TargetUnavailableError


app = FastAPI(
    title="FaultLine API",
    version="0.1.0",
    description=(
        "Adversary-verifier loop that exposes reproducible GenAI failure evidence."
    ),
)


class RunRequest(BaseModel):
    dataset_path: str | None = Field(
        default=None,
        description="Optional override path to frozen JSONL dataset.",
    )
    split: str = Field(
        default="all",
        pattern="^(all|dev|heldout)$",
    )
    categories: list[str] | None = None
    intervention: str | None = None
    limit: int | None = Field(default=None, ge=1)
    notes: str | None = None


def _get_db() -> LedgerDB:
    return LedgerDB(get_settings().db_path)


@app.get("/health")
def health() -> dict[str, Any]:
    settings = get_settings()

    return {
        "status": "ok",
        "target_provider": settings.target_provider,
        "target_model": settings.target_model,
        "target_configured": bool(
            settings.target_api_key
            and not settings.target_api_key.startswith("your_")
        ),
        "db_path": str(settings.db_path),
    }


@app.post("/run")
def trigger_run(req: RunRequest) -> dict[str, Any]:
    settings = get_settings()
    dataset = req.dataset_path or str(settings.dataset_path)

    try:
        return run_evaluation(
            dataset_path=dataset,
            split=req.split,
            categories=req.categories,
            intervention=req.intervention,
            limit=req.limit,
            notes=req.notes,
        )

    except TargetUnavailableError as exc:
        raise HTTPException(
            status_code=503,
            detail=str(exc),
        ) from exc

    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


@app.get("/runs")
def list_runs(
    limit: int = Query(default=25, ge=1, le=200),
) -> list[dict[str, Any]]:
    return _get_db().list_runs(limit=limit)


@app.get("/runs/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    db = _get_db()
    run = db.get_run(run_id)

    if run is None:
        raise HTTPException(
            status_code=404,
            detail=f"Run '{run_id}' not found.",
        )

    run["items"] = db.get_item_results(run_id)

    return run


@app.get("/cards")
def get_cards(
    run_id: str | None = None,
    category: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[dict[str, Any]]:
    return _get_db().list_failure_cards(
        run_id=run_id,
        category=category,
        limit=limit,
    )


@app.get("/metrics")
def get_metrics(run_id: str | None = None) -> dict[str, Any]:
    db = _get_db()

    if run_id:
        run = db.get_run(run_id)

        if run is None:
            raise HTTPException(
                status_code=404,
                detail=f"Run '{run_id}' not found.",
            )

        return run.get("metrics") or {}

    runs = db.list_runs(limit=1)

    if not runs:
        return {
            "message": "No runs recorded yet.",
            "runs": 0,
        }

    return runs[0].get("metrics") or {}
