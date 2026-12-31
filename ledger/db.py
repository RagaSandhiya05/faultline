"""SQLite ledger for FaultLine runs, item results, and confirmed failure cards."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS runs (
    run_id TEXT PRIMARY KEY,
    timestamp TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    provider TEXT NOT NULL,
    temperature REAL NOT NULL,
    seed INTEGER NOT NULL,
    dataset_path TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    split TEXT NOT NULL,
    intervention TEXT,
    notes TEXT,
    metrics_json TEXT
);

CREATE TABLE IF NOT EXISTS item_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    category TEXT NOT NULL,
    split TEXT NOT NULL,
    base_prompt TEXT NOT NULL,
    perturbed_prompt TEXT NOT NULL,
    base_output TEXT NOT NULL,
    perturbed_output TEXT,
    expected_base TEXT NOT NULL,
    expected_perturbed TEXT NOT NULL,
    base_verdict_status TEXT NOT NULL,
    base_verdict_evidence TEXT NOT NULL,
    perturbed_verdict_status TEXT,
    perturbed_verdict_evidence TEXT,
    verifier_name TEXT NOT NULL,
    is_refusal INTEGER NOT NULL DEFAULT 0,
    is_confirmed_break INTEGER NOT NULL DEFAULT 0,
    is_flagged INTEGER NOT NULL DEFAULT 0,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
);

CREATE TABLE IF NOT EXISTS failure_cards (
    card_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    item_id TEXT NOT NULL,
    category TEXT NOT NULL,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    temperature REAL NOT NULL,
    seed INTEGER NOT NULL,
    timestamp TEXT NOT NULL,
    dataset_hash TEXT NOT NULL,
    base_prompt TEXT NOT NULL,
    perturbed_prompt TEXT NOT NULL,
    model_output TEXT NOT NULL,
    expected_value TEXT NOT NULL,
    verifier_name TEXT NOT NULL,
    evidence TEXT NOT NULL,
    status TEXT NOT NULL,
    notes TEXT,
    json_path TEXT,
    md_path TEXT,
    FOREIGN KEY (run_id) REFERENCES runs(run_id)
);

CREATE INDEX IF NOT EXISTS idx_item_results_run
ON item_results(run_id);

CREATE INDEX IF NOT EXISTS idx_failure_cards_run
ON failure_cards(run_id);

CREATE INDEX IF NOT EXISTS idx_failure_cards_category
ON failure_cards(category);
"""


class LedgerDB:
    """Thin SQLite wrapper for storing and querying FaultLine evidence."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(str(self.db_path))
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")

        try:
            yield conn
            conn.commit()

        except Exception:
            conn.rollback()
            raise

        finally:
            conn.close()

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(SCHEMA_SQL)

    def create_run(
        self,
        *,
        run_id: str,
        timestamp: str,
        model_name: str,
        model_version: str,
        provider: str,
        temperature: float,
        seed: int,
        dataset_path: str,
        dataset_hash: str,
        split: str = "all",
        intervention: str | None = None,
        notes: str | None = None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO runs (
                    run_id,
                    timestamp,
                    model_name,
                    model_version,
                    provider,
                    temperature,
                    seed,
                    dataset_path,
                    dataset_hash,
                    split,
                    intervention,
                    notes,
                    metrics_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_id,
                    timestamp,
                    model_name,
                    model_version,
                    provider,
                    temperature,
                    seed,
                    dataset_path,
                    dataset_hash,
                    split,
                    intervention,
                    notes,
                    None,
                ),
            )

    def save_run_metrics(
        self,
        run_id: str,
        metrics: dict[str, Any],
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE runs SET metrics_json = ? WHERE run_id = ?",
                (json.dumps(metrics, indent=2), run_id),
            )

    def insert_item_result(self, row: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO item_results (
                    run_id,
                    item_id,
                    category,
                    split,
                    base_prompt,
                    perturbed_prompt,
                    base_output,
                    perturbed_output,
                    expected_base,
                    expected_perturbed,
                    base_verdict_status,
                    base_verdict_evidence,
                    perturbed_verdict_status,
                    perturbed_verdict_evidence,
                    verifier_name,
                    is_refusal,
                    is_confirmed_break,
                    is_flagged,
                    timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    row["run_id"],
                    row["item_id"],
                    row["category"],
                    row["split"],
                    row["base_prompt"],
                    row["perturbed_prompt"],
                    row["base_output"],
                    row.get("perturbed_output"),
                    row["expected_base"],
                    row["expected_perturbed"],
                    row["base_verdict_status"],
                    row["base_verdict_evidence"],
                    row.get("perturbed_verdict_status"),
                    row.get("perturbed_verdict_evidence"),
                    row["verifier_name"],
                    int(bool(row.get("is_refusal", False))),
                    int(bool(row.get("is_confirmed_break", False))),
                    int(bool(row.get("is_flagged", False))),
                    row["timestamp"],
                ),
            )

    def insert_failure_card(self, card: dict[str, Any]) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO failure_cards (
                    card_id,
                    run_id,
                    item_id,
                    category,
                    model_name,
                    model_version,
                    temperature,
                    seed,
                    timestamp,
                    dataset_hash,
                    base_prompt,
                    perturbed_prompt,
                    model_output,
                    expected_value,
                    verifier_name,
                    evidence,
                    status,
                    notes,
                    json_path,
                    md_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card["card_id"],
                    card["run_id"],
                    card["item_id"],
                    card["category"],
                    card["model_name"],
                    card["model_version"],
                    card["temperature"],
                    card["seed"],
                    card["timestamp"],
                    card["dataset_hash"],
                    card["base_prompt"],
                    card["perturbed_prompt"],
                    card["model_output"],
                    card["expected_value"],
                    card["verifier_name"],
                    card["evidence"],
                    card["status"],
                    card.get("notes", ""),
                    card.get("json_path"),
                    card.get("md_path"),
                ),
            )

    def get_run(self, run_id: str) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM runs WHERE run_id = ?",
                (run_id,),
            ).fetchone()

            if not row:
                return None

            result = dict(row)

            if result.get("metrics_json"):
                result["metrics"] = json.loads(result["metrics_json"])
            else:
                result["metrics"] = None

            return result

    def list_runs(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM runs ORDER BY timestamp DESC LIMIT ?",
                (limit,),
            ).fetchall()

            out: list[dict[str, Any]] = []

            for row in rows:
                d = dict(row)
                d["metrics"] = (
                    json.loads(d["metrics_json"])
                    if d.get("metrics_json")
                    else None
                )
                out.append(d)

            return out

    def get_item_results(self, run_id: str) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM item_results WHERE run_id = ? ORDER BY id ASC",
                (run_id,),
            ).fetchall()

            return [dict(r) for r in rows]

    def list_failure_cards(
        self,
        *,
        run_id: str | None = None,
        category: str | None = None,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if run_id:
            clauses.append("run_id = ?")
            params.append(run_id)

        if category:
            clauses.append("category = ?")
            params.append(category)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        params.append(limit)

        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT *
                FROM failure_cards
                {where}
                ORDER BY timestamp DESC
                LIMIT ?
                """,
                params,
            ).fetchall()

            return [dict(r) for r in rows]
