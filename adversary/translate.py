"""Optional helper to translate questions into Tamil or Hindi using a configured LLM client."""

from __future__ import annotations

from target.client import OpenAICompatibleClient


SUPPORTED_LANGUAGES = {
    "ta": "Tamil",
    "hi": "Hindi",
}


def translate_prompt(
    prompt: str,
    target_lang: str,
    client: OpenAICompatibleClient,
) -> str:
    """Translate a question into Tamil ('ta') or Hindi ('hi') while preserving numbers/entities."""

    lang_name = SUPPORTED_LANGUAGES.get(target_lang)

    if not lang_name:
        raise ValueError(
            f"Unsupported language {target_lang!r}. "
            f"Choose from: {sorted(SUPPORTED_LANGUAGES)}"
        )

    instruction = (
        f"Translate the following question accurately into {lang_name}. "
        "Keep all numbers, units, and proper nouns intact. "
        "Output only the translation.\n\n"
        f"{prompt}"
    )

    return client.query(instruction).text
