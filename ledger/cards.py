"""Builds reproducible failure cards as JSON and Markdown artifacts."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def render_card_markdown(card: dict[str, Any]) -> str:
    """Render a failure card dict as clean, reproducible Markdown."""

    return f"""# FaultLine Failure Card: `{card['card_id']}`

- **Status:** `{card['status']}`
- **Category:** `{card['category']}`
- **Run ID:** `{card['run_id']}`
- **Item ID:** `{card['item_id']}`
- **Timestamp (UTC):** `{card['timestamp']}`
- **Model:** `{card['model_name']}` (version: `{card['model_version']}`)
- **Parameters:** `temperature={card['temperature']}`, `seed={card['seed']}`
- **Dataset SHA-256:** `{card['dataset_hash']}`
- **Verifier:** `{card['verifier_name']}`

## Base Prompt
```text
{card['base_prompt']}
```

## Perturbed Prompt
```text
{card['perturbed_prompt']}
```

## Expected Value
`{card['expected_value']}`

## Model Output
```text
{card['model_output']}
```

## Verifier Evidence
{card['evidence']}

## Notes
{card.get('notes', '') or '_None_'}
"""


def write_failure_card(
    card: dict[str, Any],
    cards_dir: str | Path,
) -> tuple[str, str]:
    """Write a failure card as both JSON and Markdown, returning (json_path, md_path)."""

    out_dir = Path(cards_dir) / str(card["run_id"])
    out_dir.mkdir(parents=True, exist_ok=True)

    safe_id = "".join(
        c if c.isalnum() or c in ("-", "_") else "_"
        for c in str(card["card_id"])
    )

    json_path = out_dir / f"{safe_id}.json"
    md_path = out_dir / f"{safe_id}.md"

    json_path.write_text(
        json.dumps(card, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    md_path.write_text(
        render_card_markdown(card),
        encoding="utf-8",
    )

    return str(json_path), str(md_path)
