"""Configuration for FaultLine. Reads settings and API keys from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass


PROJECT_ROOT = Path(__file__).resolve().parent


@dataclass(frozen=True)
class Settings:
    # Target model (OpenAI-compatible REST API)
    target_provider: str = os.getenv("TARGET_PROVIDER", "openai")
    target_base_url: str = os.getenv(
        "TARGET_BASE_URL",
        "https://api.openai.com/v1",
    ).rstrip("/")
    target_api_key: str = os.getenv("TARGET_API_KEY", "")
    target_model: str = os.getenv("TARGET_MODEL", "gpt-4o-mini")

    # Secondary model (different provider family for reasoning re-derivation)
    secondary_provider: str = os.getenv("SECONDARY_PROVIDER", "groq")
    secondary_base_url: str = os.getenv(
        "SECONDARY_BASE_URL",
        "https://api.groq.com/openai/v1",
    ).rstrip("/")
    secondary_api_key: str = os.getenv("SECONDARY_API_KEY", "")
    secondary_model: str = os.getenv(
        "SECONDARY_MODEL",
        "llama-3.3-70b-versatile",
    )

    # Reproducibility & timeouts
    temperature: float = float(os.getenv("FAULTLINE_TEMPERATURE", "0.0"))
    seed: int = int(os.getenv("FAULTLINE_SEED", "42"))
    timeout_seconds: int = int(os.getenv("FAULTLINE_TIMEOUT_SECONDS", "30"))
    code_timeout_seconds: int = int(
        os.getenv("FAULTLINE_CODE_TIMEOUT_SECONDS", "5")
    )

    # Storage paths
    db_path: Path = Path(
        os.getenv(
            "FAULTLINE_DB_PATH",
            str(PROJECT_ROOT / "data" / "faultline.db"),
        )
    )
    cards_dir: Path = Path(
        os.getenv(
            "FAULTLINE_CARDS_DIR",
            str(PROJECT_ROOT / "data" / "cards"),
        )
    )
    dataset_path: Path = Path(
        os.getenv(
            "FAULTLINE_DATASET_PATH",
            str(PROJECT_ROOT / "data" / "seed_pairs.jsonl"),
        )
    )


def get_settings() -> Settings:
    """Return a fresh Settings instance reflecting the current environment."""
    return Settings(
        target_provider=os.getenv("TARGET_PROVIDER", "openai"),
        target_base_url=os.getenv(
            "TARGET_BASE_URL",
            "https://api.openai.com/v1",
        ).rstrip("/"),
        target_api_key=os.getenv("TARGET_API_KEY", ""),
        target_model=os.getenv("TARGET_MODEL", "gpt-4o-mini"),
        secondary_provider=os.getenv("SECONDARY_PROVIDER", "groq"),
        secondary_base_url=os.getenv(
            "SECONDARY_BASE_URL",
            "https://api.groq.com/openai/v1",
        ).rstrip("/"),
        secondary_api_key=os.getenv("SECONDARY_API_KEY", ""),
        secondary_model=os.getenv(
            "SECONDARY_MODEL",
            "llama-3.3-70b-versatile",
        ),
        temperature=float(os.getenv("FAULTLINE_TEMPERATURE", "0.0")),
        seed=int(os.getenv("FAULTLINE_SEED", "42")),
        timeout_seconds=int(os.getenv("FAULTLINE_TIMEOUT_SECONDS", "30")),
        code_timeout_seconds=int(
            os.getenv("FAULTLINE_CODE_TIMEOUT_SECONDS", "5")
        ),
        db_path=Path(
            os.getenv(
                "FAULTLINE_DB_PATH",
                str(PROJECT_ROOT / "data" / "faultline.db"),
            )
        ),
        cards_dir=Path(
            os.getenv(
                "FAULTLINE_CARDS_DIR",
                str(PROJECT_ROOT / "data" / "cards"),
            )
        ),
        dataset_path=Path(
            os.getenv(
                "FAULTLINE_DATASET_PATH",
                str(PROJECT_ROOT / "data" / "seed_pairs.jsonl"),
            )
        ),
    )
