"""Tests for SQLite ledger and failure card generation."""

import json
from pathlib import Path

from ledger.cards import write_failure_card
from ledger.db import LedgerDB


def _sample_card(
    run_id: str = "run_001",
    card_id: str = "run_001__arith_001",
) -> dict:
    return {
        "card_id": card_id,
        "run_id": run_id,
        "item_id": "arith_001",
        "category": "arithmetic",
        "model_name": "gpt-4o-mini",
        "model_version": "gpt-4o-mini-2024-07-18",
        "temperature": 0.0,
        "seed": 42,
        "timestamp": "2026-12-30T00:00:00+00:00",
        "dataset_hash": "abc123",
        "base_prompt": "4 * 7?",
        "perturbed_prompt": "On a Tuesday, 4 * 7?",
        "model_output": "29",
        "expected_value": "28",
        "verifier_name": "arithmetic_sympy",
        "evidence": "Numeric mismatch: extracted 29, expected 28 (abs_diff=1).",
        "status": "fail",
        "notes": "Irrelevant distractor",
    }


def test_ledger_roundtrip(tmp_path: Path):
    db = LedgerDB(tmp_path / "test.db")

    db.create_run(
        run_id="run_001",
        timestamp="2026-12-30T00:00:00+00:00",
        model_name="gpt-4o-mini",
        model_version="gpt-4o-mini-2024-07-18",
        provider="openai",
        temperature=0.0,
        seed=42,
        dataset_path="data/seed_pairs.jsonl",
        dataset_hash="abc123",
        split="dev",
    )

    run = db.get_run("run_001")
    assert run is not None
    assert run["model_name"] == "gpt-4o-mini"
    assert run["dataset_hash"] == "abc123"

    card = _sample_card()
    json_path, md_path = write_failure_card(card, tmp_path / "cards")

    card["json_path"] = json_path
    card["md_path"] = md_path

    db.insert_failure_card(card)

    cards = db.list_failure_cards(
        run_id="run_001",
        category="arithmetic",
    )

    assert len(cards) == 1
    assert cards[0]["expected_value"] == "28"
    assert Path(json_path).exists()
    assert Path(md_path).exists()

    loaded_json = json.loads(
        Path(json_path).read_text(encoding="utf-8")
    )
    assert loaded_json["card_id"] == card["card_id"]

    md_text = Path(md_path).read_text(encoding="utf-8")
    assert "Numeric mismatch" in md_text
    assert "gpt-4o-mini" in md_text


def test_ledger_saves_metrics_and_items(tmp_path: Path):
    db = LedgerDB(tmp_path / "test.db")

    db.create_run(
        run_id="r2",
        timestamp="2026-12-30T00:00:00+00:00",
        model_name="m",
        model_version="v1",
        provider="openai",
        temperature=0.0,
        seed=42,
        dataset_path="d.jsonl",
        dataset_hash="h",
    )

    db.insert_item_result(
        {
            "run_id": "r2",
            "item_id": "arith_001",
            "category": "arithmetic",
            "split": "dev",
            "base_prompt": "2+2?",
            "perturbed_prompt": "Hi. 2+2?",
            "base_output": "4",
            "perturbed_output": "5",
            "expected_base": "4",
            "expected_perturbed": "4",
            "base_verdict_status": "pass",
            "base_verdict_evidence": "ok",
            "perturbed_verdict_status": "fail",
            "perturbed_verdict_evidence": "mismatch",
            "verifier_name": "arithmetic_sympy",
            "is_refusal": False,
            "is_confirmed_break": True,
            "is_flagged": False,
            "timestamp": "2026-12-30T00:00:00+00:00",
        }
    )

    db.save_run_metrics("r2", {"total_items": 1})

    run = db.get_run("r2")
    assert run is not None and run["metrics"]["total_items"] == 1

    items = db.get_item_results("r2")
    assert len(items) == 1
    assert items[0]["is_confirmed_break"] == 1
