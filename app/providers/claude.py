"""Placeholder Claude provider. Note from the doc: a Claude Pro/Max chat
subscription is NOT the same thing as Anthropic API credits — don't wire
this up assuming one implies the other. Fill in with the anthropic SDK if
API credits become available."""
from __future__ import annotations

from app.config import settings
from app.providers.base import ModelResponse


class ClaudeProvider:
    name = "claude"

    def __init__(self, model: str = "claude-sonnet-5", api_key: str | None = None):
        self.model = model
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        if not self.api_key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")

    async def generate(self, messages: list[dict], tools: list[dict] | None = None) -> ModelResponse:
        raise NotImplementedError(
            "ClaudeProvider is a placeholder — implement using the anthropic "
            "SDK if/when API credits become available."
        )
