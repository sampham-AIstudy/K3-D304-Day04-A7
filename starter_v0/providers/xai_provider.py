from __future__ import annotations

import os

from providers.openai_provider import OpenAIProvider


class XAIProvider(OpenAIProvider):
    """xAI uses an OpenAI-compatible Chat Completions surface."""

    def __init__(self) -> None:
        super().__init__(
            api_key_env="XAI_API_KEY",
            base_url=os.getenv("XAI_BASE_URL", "https://api.x.ai/v1"),
            default_model="grok-4.5",
        )
