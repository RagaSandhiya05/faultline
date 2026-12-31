"""Target LLM client with strict reproducibility logging.

Supports any OpenAI-compatible chat-completions API (OpenAI, Groq, Together,
OpenRouter, local Ollama/vLLM, etc.). Fails loudly when the model or API key
is unavailable — never fabricates or mocks outputs.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

import requests


class TargetUnavailableError(RuntimeError):
    """Raised when the configured target or secondary model cannot be reached."""


@dataclass(frozen=True)
class ModelResponse:
    text: str
    model_name: str
    model_version: str
    provider: str
    temperature: float
    seed: int
    timestamp: str
    raw_usage: dict[str, Any]


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class OpenAICompatibleClient:
    """Minimal REST client for OpenAI-compatible /chat/completions endpoints."""

    def __init__(
        self,
        *,
        provider: str,
        base_url: str,
        api_key: str,
        model: str,
        temperature: float = 0.0,
        seed: int = 42,
        timeout_seconds: int = 30,
    ) -> None:
        self.provider = provider
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.seed = seed
        self.timeout_seconds = timeout_seconds

    def is_configured(self) -> bool:
        return bool(
            self.api_key
            and not self.api_key.startswith("your_")
            and self.model
            and self.base_url
        )

    def query(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
    ) -> ModelResponse:
        if not self.is_configured():
            raise TargetUnavailableError(
                f"Model provider '{self.provider}' (model='{self.model}') is not configured. "
                "Set the API key in your environment (see .env.example). "
                "FaultLine never fabricates model responses."
            )

        url = f"{self.base_url}/chat/completions"

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        messages: list[dict[str, str]] = []

        if system_prompt:
            messages.append(
                {"role": "system", "content": system_prompt}
            )

        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": self.temperature,
            "seed": self.seed,
        }

        timestamp = _utc_now_iso()

        try:
            resp = requests.post(
                url,
                headers=headers,
                json=payload,
                timeout=self.timeout_seconds,
            )
        except requests.RequestException as exc:
            raise TargetUnavailableError(
                f"Failed to reach {self.provider} endpoint '{url}': {exc}"
            ) from exc

        if resp.status_code >= 400:
            detail = resp.text[:400]

            raise TargetUnavailableError(
                f"Provider '{self.provider}' returned HTTP {resp.status_code} "
                f"for model '{self.model}': {detail}"
            )

        try:
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            model_version = str(data.get("model") or self.model)
            usage = data.get("usage") or {}
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise TargetUnavailableError(
                f"Unexpected response format from '{self.provider}': {exc}"
            ) from exc

        return ModelResponse(
            text=str(text).strip(),
            model_name=self.model,
            model_version=model_version,
            provider=self.provider,
            temperature=self.temperature,
            seed=self.seed,
            timestamp=timestamp,
            raw_usage=usage if isinstance(usage, dict) else {},
        )
